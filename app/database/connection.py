"""
Database connection management for the NIFTY 50 Trading System

This module handles PostgreSQL database connections with connection pooling,
retry logic, and proper error handling.
"""

import asyncio
from typing import Optional
import asyncpg
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# SQLAlchemy base class for models
Base = declarative_base()

# Update the DatabaseManager class to handle connection more robustly
class DatabaseManager:
    """Manages database connections and sessions"""
    
    def __init__(self):
        self.engine = None
        self.session_factory = None
        self.pool = None
        self._initialized = False
        self._lock = asyncio.Lock()  # Add a lock for thread-safe initialization
    
    async def initialize(self):
        """Initialize database connections and connection pool"""
        async with self._lock:  # Ensure only one initialization at a time
            if self._initialized:
                return
            
            try:
                # Create SQLAlchemy async engine
                self.engine = create_async_engine(
                    settings.DATABASE_URL,
                    echo=settings.DEBUG,
                    pool_size=15,  # Increase pool size for better concurrency
                    max_overflow=30,
                    pool_pre_ping=True,
                    pool_recycle=3600,  # Recycle connections every hour
                    connect_args={
                        "command_timeout": 60,  # Add command timeout
                        "server_settings": {"jit": "off"}
                    }
                )
                
                # Create session factory
                self.session_factory = async_sessionmaker(
                    bind=self.engine,
                    class_=AsyncSession,
                    expire_on_commit=False,
                    autoflush=False
                )
                
                # Create asyncpg connection pool for raw queries
                self.pool = await asyncpg.create_pool(
                    settings.DATABASE_URL.replace("+asyncpg", ""),
                    min_size=settings.DATABASE_POOL_SIZE,
                    max_size=settings.DATABASE_MAX_OVERFLOW,
                    command_timeout=settings.DATABASE_POOL_TIMEOUT,
                    server_settings={
                        'jit': 'off'
                    }
                )
                
                self._initialized = True
                logger.info("Database connections initialized successfully")
                
            except Exception as e:
                logger.error("Failed to initialize database connections", error=str(e))
                # Try to close any partial connections
                await self.close()
                raise

    async def refresh_connection(self):
        """Refresh database connections"""
        await self.close()
        await self.initialize()

    async def close(self):
        """Close all database connections"""
        if self.pool:
            await self.pool.close()
        
        if self.engine:
            await self.engine.dispose()
        
        self._initialized = False
        logger.info("Database connections closed")

    @asynccontextmanager
    async def get_session(self):
        """Get an async database session with automatic cleanup"""
        if not self._initialized:
            await self.initialize()
        
        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception as e:
                await session.rollback()
                logger.error("Database session error", error=str(e))
                # Mark session as failed and try to reinitialize
                self._initialized = False
                await self.initialize()
                raise
            finally:
                await session.close()

    @asynccontextmanager
    async def get_connection(self):
        """Get a raw asyncpg connection from the pool"""
        if not self._initialized:
            await self.initialize()
        
        async with self.pool.acquire() as connection:
            try:
                yield connection
            except Exception as e:
                logger.error("Database connection error", error=str(e))
                # Mark connection as failed and try to reinitialize
                self._initialized = False
                await self.initialize()
                raise

    async def execute_raw_query(self, query: str, *args):
        """Execute a raw SQL query with parameters"""
        async with self.get_connection() as conn:
            return await conn.fetch(query, *args)
    
    async def execute_raw_command(self, command: str, *args):
        """Execute a raw SQL command (INSERT, UPDATE, DELETE)"""
        async with self.get_connection() as conn:
            return await conn.execute(command, *args)
    
    async def test_connection(self) -> bool:
        """Test database connectivity"""
        try:
            async with self.get_connection() as conn:
                result = await conn.fetchval("SELECT 1")
                return result == 1
        except Exception as e:
            logger.error("Database connection test failed", error=str(e))
            return False

# Global database manager instance
database_manager = DatabaseManager()

# Dependency for FastAPI routes
async def get_db_session():
    """FastAPI dependency for database sessions"""
    async with db_manager.get_session() as session:
        yield session
