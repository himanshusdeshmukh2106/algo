"""
Database operations service for the NIFTY 50 Trading System

This module provides high-level database operations for all models
with proper error handling and transaction management.
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from decimal import Decimal
import uuid

from sqlalchemy import select, update, delete, and_, or_, desc, asc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database.connection import database_manager
from app.models.database import CandleData, ConsolidationBox, Trade, Indicator, TradingSignal, SystemEvent
from app.core.logging import get_logger

logger = get_logger(__name__)

class DatabaseService:
    """High-level database operations service"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    # Candle Data Operations
    async def store_candle_data(self, candles: List[Dict[str, Any]]) -> int:
        """Store multiple candle data records"""
        try:
            candle_objects = []
            for candle in candles:
                candle_obj = CandleData(
                    symbol=candle["symbol"],
                    timestamp=candle["timestamp"],
                    open=Decimal(str(candle["open"])),
                    high=Decimal(str(candle["high"])),
                    low=Decimal(str(candle["low"])),
                    close=Decimal(str(candle["close"])),
                    volume=candle["volume"]
                )
                candle_objects.append(candle_obj)
            
            self.session.add_all(candle_objects)
            await self.session.commit()
            
            logger.info(f"Stored {len(candle_objects)} candle records")
            return len(candle_objects)
            
        except IntegrityError as e:
            await self.session.rollback()
            logger.warning("Duplicate candle data ignored", error=str(e))
            return 0
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to store candle data", error=str(e))
            raise
    
    async def get_latest_candles(self, symbol: str, limit: int = 100) -> List[CandleData]:
        """Get latest candles for a symbol"""
        try:
            query = select(CandleData).where(
                CandleData.symbol == symbol
            ).order_by(desc(CandleData.timestamp)).limit(limit)
            
            result = await self.session.execute(query)
            candles = result.scalars().all()
            
            return list(reversed(candles))  # Return in chronological order
            
        except Exception as e:
            logger.error("Failed to get latest candles", symbol=symbol, error=str(e))
            raise
    
    async def get_trading_statistics(self, symbol: str = None, days: int = 30) -> Dict[str, Any]:
        """Get trading statistics"""
        try:
            # Base query for closed trades in the last N days
            base_query = (
                select(Trade)
                .where(
                    and_(
                        Trade.status == "CLOSED",
                        Trade.entry_time >= datetime.now() - timedelta(days=days)
                    )
                )
            )
            
            if symbol:
                base_query = base_query.where(Trade.symbol == symbol)
            
            result = await self.session.execute(base_query)
            trades = result.scalars().all()
            
            if not trades:
                return {
                    "total_trades": 0,
                    "winning_trades": 0,
                    "losing_trades": 0,
                    "win_rate": 0.0,
                    "total_pnl": 0.0,
                    "avg_pnl": 0.0,
                    "max_profit": 0.0,
                    "max_loss": 0.0
                }
            
            # Calculate statistics
            total_trades = len(trades)
            winning_trades = len([t for t in trades if t.pnl and t.pnl > 0])
            losing_trades = len([t for t in trades if t.pnl and t.pnl < 0])
            total_pnl = sum(float(t.pnl) for t in trades if t.pnl)
            
            stats = {
                "total_trades": total_trades,
                "winning_trades": winning_trades,
                "losing_trades": losing_trades,
                "win_rate": (winning_trades / total_trades * 100) if total_trades > 0 else 0.0,
                "total_pnl": total_pnl,
                "avg_pnl": total_pnl / total_trades if total_trades > 0 else 0.0,
                "max_profit": max((float(t.pnl) for t in trades if t.pnl), default=0.0),
                "max_loss": min((float(t.pnl) for t in trades if t.pnl), default=0.0)
            }
            
            return stats
            
        except Exception as e:
            logger.error("Failed to get trading statistics", error=str(e))
            return {
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "total_pnl": 0.0,
                "avg_pnl": 0.0,
                "max_profit": 0.0,
                "max_loss": 0.0
            }

    async def get_active_trades(self, symbol: Optional[str] = None) -> List[Trade]:
        """Get all active trades"""
        try:
            query = select(Trade).where(Trade.status == "OPEN")
            
            if symbol:
                query = query.where(Trade.symbol == symbol)
            
            query = query.order_by(desc(Trade.entry_time))
            result = await self.session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error("Failed to get active trades", error=str(e))
            raise
    
    async def get_trade_by_id(self, trade_id: str) -> Optional[Trade]:
        """Get trade by ID"""
        try:
            query = select(Trade).where(Trade.id == trade_id)
            result = await self.session.execute(query)
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error("Failed to get trade by ID", trade_id=trade_id, error=str(e))
            raise
    
    async def update_trade(self, trade_id: str, updates: Dict[str, Any]) -> bool:
        """Update trade record"""
        try:
            # Convert decimal fields
            if "entry_price" in updates and updates["entry_price"] is not None:
                updates["entry_price"] = Decimal(str(updates["entry_price"]))
            if "exit_price" in updates and updates["exit_price"] is not None:
                updates["exit_price"] = Decimal(str(updates["exit_price"]))
            if "stop_loss" in updates and updates["stop_loss"] is not None:
                updates["stop_loss"] = Decimal(str(updates["stop_loss"]))
            if "target" in updates and updates["target"] is not None:
                updates["target"] = Decimal(str(updates["target"]))
            if "pnl" in updates and updates["pnl"] is not None:
                updates["pnl"] = Decimal(str(updates["pnl"]))
            
            query = update(Trade).where(Trade.id == trade_id).values(**updates)
            result = await self.session.execute(query)
            await self.session.commit()
            
            return result.rowcount > 0
            
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to update trade", trade_id=trade_id, error=str(e))
            raise

# Dependency injection for database service
async def get_db_service():
    """Get database service instance"""
    async with database_manager.get_session() as session:
        yield DatabaseService(session)

# Global database service instance for backward compatibility
class GlobalDatabaseService:
    async def __getattr__(self, name):
        async with database_manager.get_session() as session:
            service = DatabaseService(session)
            return getattr(service, name)

db_service = GlobalDatabaseService()