#!/usr/bin/env python3
"""
Simple RL Database Tables Creation

Creates just the essential RL tables without complex functions/triggers.
"""

import asyncio
import sys
from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings

def get_async_engine():
    """Get async database engine"""
    return create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30
    )

async def create_rl_tables():
    """Create essential RL tables"""
    engine = get_async_engine()
    
    try:
        # Read the simple SQL file
        sql_file = project_root / "app" / "database" / "rl_tables_simple.sql"
        
        if not sql_file.exists():
            print(f"SQL file not found: {sql_file}")
            return False
        
        sql_content = sql_file.read_text()
        
        # Split into individual CREATE TABLE statements
        statements = []
        current_statement = ""
        
        for line in sql_content.split('\n'):
            if line.strip().startswith('--'):
                continue
            
            current_statement += line + '\n'
            
            if line.strip().endswith(');'):
                if current_statement.strip():
                    statements.append(current_statement.strip())
                current_statement = ""
        
        print(f"Found {len(statements)} CREATE TABLE statements")
        
        # Execute each statement
        async with engine.begin() as conn:
            for i, statement in enumerate(statements, 1):
                try:
                    await conn.execute(text(statement))
                    print(f"✓ Created table {i}/{len(statements)}")
                except Exception as e:
                    print(f"⚠ Table {i} creation failed (may already exist): {e}")
        
        # Verify tables were created
        async with engine.begin() as conn:
            result = await conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name LIKE '%rl_%'
                ORDER BY table_name
            """))
            tables = [row[0] for row in result.fetchall()]
            
            print(f"\n✓ RL tables created: {len(tables)}")
            for table in tables:
                print(f"  - {table}")
        
        return True
        
    except Exception as e:
        print(f"Error: {e}")
        return False
    finally:
        await engine.dispose()

if __name__ == "__main__":
    print("🗄️ Creating RL Database Tables...")
    success = asyncio.run(create_rl_tables())
    if success:
        print("\n✅ RL database tables created successfully!")
    else:
        print("\n❌ Failed to create RL database tables")
        sys.exit(1)