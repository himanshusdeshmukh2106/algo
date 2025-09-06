"""
Database operations and CRUD functionality for the NIFTY 50 Trading System

This module provides high-level database operations with comprehensive error handling,
validation, transaction management, and performance monitoring.
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from decimal import Decimal
import uuid

from sqlalchemy import select, update, delete, and_, or_, desc, asc, func
from sqlalchemy.orm import selectinload
from sqlalchemy.exc import IntegrityError, SQLAlchemyError, OperationalError

from app.database.connection import database_manager
from app.models.database import CandleData, ConsolidationBox, Trade, Indicator, TradingSignal, SystemEvent
from app.core.logging import get_logger, log_exception, ErrorHandler, PerformanceMonitor
from app.core.error_handling import (
    error_recovery_manager, ErrorCategory, ErrorSeverity, 
    with_retry, RetryConfig, safe_execute_async
)

logger = get_logger(__name__)

# Database operation retry configuration
DB_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    base_delay=0.5,
    max_delay=5.0,
    exponential_base=2.0
)

class DatabaseService:
    """Enhanced database operations service with comprehensive error handling"""
    
    def __init__(self):
        self.error_handler = ErrorHandler(logger, "DatabaseService")
    
    async def store_candle_data(self, candles: List[Dict[str, Any]]) -> int:
        """Store multiple candle data records with error handling and retry logic"""
        
        async def _store_operation():
            async with database_manager.get_session() as session:
                candle_objects = []
                
                for candle in candles:
                    try:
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
                    except (ValueError, KeyError) as e:
                        await error_recovery_manager.handle_error(
                            e, ErrorCategory.VALIDATION, ErrorSeverity.MEDIUM,
                            "DatabaseService", "store_candle_data",
                            {"candle_data": candle}
                        )
                        continue
                
                if not candle_objects:
                    return 0
                
                with PerformanceMonitor(logger, "store_candle_data") as monitor:
                    monitor.add_context(candle_count=len(candle_objects))
                    
                    session.add_all(candle_objects)
                    await session.commit()
                    
                    logger.info("Stored candle records", 
                              count=len(candle_objects),
                              symbols=list(set(c.symbol for c in candle_objects)))
                    
                    return len(candle_objects)
        
        try:
            return await with_retry(_store_operation, DB_RETRY_CONFIG)
        
        except IntegrityError as e:
            logger.warning("Duplicate candle data detected", error=str(e))
            return 0
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.DATABASE, ErrorSeverity.HIGH,
                "DatabaseService", "store_candle_data",
                {"candle_count": len(candles)}
            )
            return 0
    
    async def get_recent_candles(self, symbol: str, limit: int = 100) -> List[CandleData]:
        """Get recent candles for a symbol"""
        try:
            async with db_manager.get_session() as session:
                stmt = (
                    select(CandleData)
                    .where(CandleData.symbol == symbol)
                    .order_by(desc(CandleData.timestamp))
                    .limit(limit)
                )
                
                result = await session.execute(stmt)
                candles = result.scalars().all()
                
                return list(reversed(candles))  # Return in chronological order
                
        except Exception as e:
            logger.error("Failed to get recent candles", symbol=symbol, error=str(e))
            return []
    
    async def get_candles_in_range(self, symbol: str, start_time: datetime, end_time: datetime) -> List[CandleData]:
        """Get candles within a time range"""
        try:
            async with db_manager.get_session() as session:
                stmt = (
                    select(CandleData)
                    .where(
                        and_(
                            CandleData.symbol == symbol,
                            CandleData.timestamp >= start_time,
                            CandleData.timestamp <= end_time
                        )
                    )
                    .order_by(asc(CandleData.timestamp))
                )
                
                result = await session.execute(stmt)
                return result.scalars().all()
                
        except Exception as e:
            logger.error("Failed to get candles in range", symbol=symbol, error=str(e))
            return []
    
    async def store_consolidation_box(self, box_data: Dict[str, Any]) -> Optional[ConsolidationBox]:
        """Store a consolidation box pattern"""
        try:
            async with db_manager.get_session() as session:
                box = ConsolidationBox(
                    symbol=box_data["symbol"],
                    start_time=box_data["start_time"],
                    end_time=box_data["end_time"],
                    high=Decimal(str(box_data["high"])),
                    low=Decimal(str(box_data["low"])),
                    candle_count=box_data.get("candle_count", 3),
                    avg_body_size_percent=Decimal(str(box_data.get("avg_body_size_percent", 0)))
                )
                
                session.add(box)
                await session.commit()
                await session.refresh(box)
                
                logger.info("Stored consolidation box", symbol=box.symbol, box_id=box.id)
                return box
                
        except Exception as e:
            logger.error("Failed to store consolidation box", error=str(e))
            return None
    
    async def get_active_consolidation_boxes(self, symbol: str = None) -> List[ConsolidationBox]:
        """Get active consolidation boxes"""
        try:
            async with db_manager.get_session() as session:
                stmt = select(ConsolidationBox).where(ConsolidationBox.is_active == True)
                
                if symbol:
                    stmt = stmt.where(ConsolidationBox.symbol == symbol)
                
                stmt = stmt.order_by(desc(ConsolidationBox.created_at))
                
                result = await session.execute(stmt)
                return result.scalars().all()
                
        except Exception as e:
            logger.error("Failed to get active consolidation boxes", error=str(e))
            return []
    
    async def deactivate_consolidation_box(self, box_id: int) -> bool:
        """Deactivate a consolidation box"""
        try:
            async with db_manager.get_session() as session:
                stmt = (
                    update(ConsolidationBox)
                    .where(ConsolidationBox.id == box_id)
                    .values(is_active=False)
                )
                
                await session.execute(stmt)
                await session.commit()
                
                logger.info("Deactivated consolidation box", box_id=box_id)
                return True
                
        except Exception as e:
            logger.error("Failed to deactivate consolidation box", box_id=box_id, error=str(e))
            return False
    
    async def save_trade(self, trade_data: Dict[str, Any]) -> Optional[Trade]:
        """Save a new trade"""
        try:
            async with db_manager.get_session() as session:
                trade = Trade(
                    symbol=trade_data["symbol"],
                    trade_type=trade_data["trade_type"],
                    entry_price=Decimal(str(trade_data["entry_price"])),
                    entry_time=trade_data["entry_time"],
                    stop_loss=Decimal(str(trade_data["stop_loss"])),
                    target=Decimal(str(trade_data["target"])),
                    quantity=trade_data["quantity"],
                    consolidation_box_id=trade_data.get("consolidation_box_id"),
                    adx_value=Decimal(str(trade_data.get("adx_value", 0)))
                )
                
                session.add(trade)
                await session.commit()
                await session.refresh(trade)
                
                logger.info("Saved new trade", trade_id=trade.id, symbol=trade.symbol)
                return trade
                
        except Exception as e:
            logger.error("Failed to save trade", error=str(e))
            return None
    
    async def update_trade(self, trade_id: uuid.UUID, updates: Dict[str, Any]) -> bool:
        """Update an existing trade"""
        try:
            async with db_manager.get_session() as session:
                # Convert decimal fields
                if "exit_price" in updates and updates["exit_price"] is not None:
                    updates["exit_price"] = Decimal(str(updates["exit_price"]))
                if "pnl" in updates and updates["pnl"] is not None:
                    updates["pnl"] = Decimal(str(updates["pnl"]))
                
                stmt = (
                    update(Trade)
                    .where(Trade.id == trade_id)
                    .values(**updates)
                )
                
                result = await session.execute(stmt)
                await session.commit()
                
                if result.rowcount > 0:
                    logger.info("Updated trade", trade_id=trade_id, updates=updates)
                    return True
                else:
                    logger.warning("Trade not found for update", trade_id=trade_id)
                    return False
                
        except Exception as e:
            logger.error("Failed to update trade", trade_id=trade_id, error=str(e))
            return False
    
    async def get_active_trades(self, symbol: str = None) -> List[Trade]:
        """Get all active trades"""
        try:
            async with db_manager.get_session() as session:
                stmt = (
                    select(Trade)
                    .options(selectinload(Trade.consolidation_box))
                    .where(Trade.status == "OPEN")
                )
                
                if symbol:
                    stmt = stmt.where(Trade.symbol == symbol)
                
                stmt = stmt.order_by(desc(Trade.entry_time))
                
                result = await session.execute(stmt)
                return result.scalars().all()
                
        except Exception as e:
            logger.error("Failed to get active trades", error=str(e))
            return []
    
    async def get_trade_history(self, symbol: str = None, limit: int = 100) -> List[Trade]:
        """Get trade history"""
        try:
            async with db_manager.get_session() as session:
                stmt = (
                    select(Trade)
                    .options(selectinload(Trade.consolidation_box))
                )
                
                if symbol:
                    stmt = stmt.where(Trade.symbol == symbol)
                
                stmt = stmt.order_by(desc(Trade.entry_time)).limit(limit)
                
                result = await session.execute(stmt)
                return result.scalars().all()
                
        except Exception as e:
            logger.error("Failed to get trade history", error=str(e))
            return []
    
    async def store_indicator_value(self, symbol: str, indicator_type: str, value: float, 
                                  timestamp: datetime, period: int = 14) -> bool:
        """Store technical indicator value"""
        try:
            async with db_manager.get_session() as session:
                indicator = Indicator(
                    symbol=symbol,
                    indicator_type=indicator_type,
                    value=Decimal(str(value)),
                    timestamp=timestamp,
                    period=period
                )
                
                session.add(indicator)
                await session.commit()
                
                return True
                
        except IntegrityError:
            # Duplicate indicator value, ignore
            return True
        except Exception as e:
            logger.error("Failed to store indicator value", error=str(e))
            return False
    
    async def get_latest_indicator_value(self, symbol: str, indicator_type: str, period: int = 14) -> Optional[float]:
        """Get the latest indicator value"""
        try:
            async with db_manager.get_session() as session:
                stmt = (
                    select(Indicator)
                    .where(
                        and_(
                            Indicator.symbol == symbol,
                            Indicator.indicator_type == indicator_type,
                            Indicator.period == period
                        )
                    )
                    .order_by(desc(Indicator.timestamp))
                    .limit(1)
                )
                
                result = await session.execute(stmt)
                indicator = result.scalar_one_or_none()
                
                return float(indicator.value) if indicator else None
                
        except Exception as e:
            logger.error("Failed to get latest indicator value", error=str(e))
            return None
    
    async def save_trading_signal(self, signal_data: Dict[str, Any]) -> Optional[TradingSignal]:
        """Save a trading signal"""
        try:
            async with db_manager.get_session() as session:
                signal = TradingSignal(
                    symbol=signal_data["symbol"],
                    signal_type=signal_data["signal_type"],
                    timestamp=signal_data["timestamp"],
                    entry_price=Decimal(str(signal_data["entry_price"])),
                    stop_loss=Decimal(str(signal_data["stop_loss"])),
                    target=Decimal(str(signal_data["target"])),
                    adx_value=Decimal(str(signal_data["adx_value"])),
                    consolidation_box_id=signal_data.get("consolidation_box_id")
                )
                
                session.add(signal)
                await session.commit()
                await session.refresh(signal)
                
                logger.info("Saved trading signal", signal_id=signal.id, symbol=signal.symbol)
                return signal
                
        except Exception as e:
            logger.error("Failed to save trading signal", error=str(e))
            return None
    
    async def log_system_event(self, event_type: str, message: str, details: Dict[str, Any] = None, 
                             severity: str = "INFO") -> bool:
        """Log a system event"""
        try:
            async with db_manager.get_session() as session:
                event = SystemEvent(
                    event_type=event_type,
                    message=message,
                    details=details,
                    severity=severity
                )
                
                session.add(event)
                await session.commit()
                
                return True
                
        except Exception as e:
            logger.error("Failed to log system event", error=str(e))
            return False
    
    async def get_trading_statistics(self, symbol: str = None, days: int = 30) -> Dict[str, Any]:
        """Get trading statistics"""
        try:
            async with db_manager.get_session() as session:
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
                
                result = await session.execute(base_query)
                trades = result.scalars().all()
                
                if not trades:
                    return {"total_trades": 0}
                
                # Calculate statistics
                total_trades = len(trades)
                winning_trades = len([t for t in trades if t.pnl and t.pnl > 0])
                losing_trades = len([t for t in trades if t.pnl and t.pnl < 0])
                total_pnl = sum(float(t.pnl) for t in trades if t.pnl)
                
                stats = {
                    "total_trades": total_trades,
                    "winning_trades": winning_trades,
                    "losing_trades": losing_trades,
                    "win_rate": (winning_trades / total_trades * 100) if total_trades > 0 else 0,
                    "total_pnl": total_pnl,
                    "avg_pnl": total_pnl / total_trades if total_trades > 0 else 0,
                    "max_profit": max((float(t.pnl) for t in trades if t.pnl), default=0),
                    "max_loss": min((float(t.pnl) for t in trades if t.pnl), default=0)
                }
                
                return stats
                
        except Exception as e:
            logger.error("Failed to get trading statistics", error=str(e))
            return {"total_trades": 0}

# Function to get database service instance
async def get_db_service():
    """Get database service with session"""
    async with database_manager.get_session() as session:
        yield DatabaseService(session)

# Global database service instance for backward compatibility
class GlobalDatabaseService:
    async def __getattr__(self, name):
        async with database_manager.get_session() as session:
            service = DatabaseService(session)
            return getattr(service, name)

db_service = GlobalDatabaseService()"""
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
    
    async def get_candles_in_range(self, symbol: str, start_time: datetime, end_time: datetime) -> List[CandleData]:
        """Get candles within a time range"""
        try:
            query = select(CandleData).where(
                and_(
                    CandleData.symbol == symbol,
                    CandleData.timestamp >= start_time,
                    CandleData.timestamp <= end_time
                )
            ).order_by(asc(CandleData.timestamp))
            
            result = await self.session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error("Failed to get candles in range", symbol=symbol, error=str(e))
            raise
    
    # Consolidation Box Operations
    async def store_consolidation_box(self, box_data: Dict[str, Any]) -> ConsolidationBox:
        """Store a consolidation box pattern"""
        try:
            box = ConsolidationBox(
                symbol=box_data["symbol"],
                start_time=box_data["start_time"],
                end_time=box_data["end_time"],
                high=Decimal(str(box_data["high"])),
                low=Decimal(str(box_data["low"])),
                candle_count=box_data.get("candle_count", 3),
                avg_body_size_percent=Decimal(str(box_data.get("avg_body_size_percent", 0)))
            )
            
            self.session.add(box)
            await self.session.commit()
            await self.session.refresh(box)
            
            logger.info(f"Stored consolidation box for {box.symbol}")
            return box
            
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to store consolidation box", error=str(e))
            raise
    
    async def get_active_consolidation_boxes(self, symbol: Optional[str] = None) -> List[ConsolidationBox]:
        """Get active consolidation boxes"""
        try:
            query = select(ConsolidationBox).where(ConsolidationBox.is_active == True)
            
            if symbol:
                query = query.where(ConsolidationBox.symbol == symbol)
            
            result = await self.session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error("Failed to get active consolidation boxes", error=str(e))
            raise
    
    async def deactivate_consolidation_box(self, box_id: int) -> bool:
        """Deactivate a consolidation box"""
        try:
            query = update(ConsolidationBox).where(
                ConsolidationBox.id == box_id
            ).values(is_active=False)
            
            result = await self.session.execute(query)
            await self.session.commit()
            
            return result.rowcount > 0
            
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to deactivate consolidation box", box_id=box_id, error=str(e))
            raise
    
    # Trade Operations
    async def save_trade(self, trade_data: Dict[str, Any]) -> Trade:
        """Save a new trade"""
        try:
            trade = Trade(
                symbol=trade_data["symbol"],
                trade_type=trade_data["trade_type"],
                entry_price=Decimal(str(trade_data["entry_price"])),
                entry_time=trade_data["entry_time"],
                stop_loss=Decimal(str(trade_data["stop_loss"])),
                target=Decimal(str(trade_data["target"])),
                quantity=trade_data["quantity"],
                consolidation_box_id=trade_data.get("consolidation_box_id"),
                adx_value=Decimal(str(trade_data.get("adx_value", 0)))
            )
            
            self.session.add(trade)
            await self.session.commit()
            await self.session.refresh(trade)
            
            logger.info(f"Saved trade for {trade.symbol}: {trade.trade_type}")
            return trade
            
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to save trade", error=str(e))
            raise
    
    async def update_trade(self, trade_id: uuid.UUID, updates: Dict[str, Any]) -> bool:
        """Update an existing trade"""
        try:
            # Convert decimal fields
            if "exit_price" in updates and updates["exit_price"] is not None:
                updates["exit_price"] = Decimal(str(updates["exit_price"]))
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
    
    async def get_active_trades(self, symbol: Optional[str] = None) -> List[Trade]:
        """Get all active trades"""
        try:
            query = select(Trade).where(Trade.status == "OPEN")
            
            if symbol:
                query = query.where(Trade.symbol == symbol)
            
            result = await self.session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error("Failed to get active trades", error=str(e))
            raise
    
    async def get_trade_history(self, symbol: Optional[str] = None, limit: int = 100) -> List[Trade]:
        """Get trade history"""
        try:
            query = select(Trade).order_by(desc(Trade.entry_time)).limit(limit)
            
            if symbol:
                query = query.where(Trade.symbol == symbol)
            
            result = await self.session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error("Failed to get trade history", error=str(e))
            raise
    
    # Indicator Operations
    async def store_indicator_value(self, symbol: str, indicator_type: str, value: float, 
                                  timestamp: datetime, period: int = 14) -> Indicator:
        """Store an indicator value"""
        try:
            indicator = Indicator(
                symbol=symbol,
                indicator_type=indicator_type,
                value=Decimal(str(value)),
                timestamp=timestamp,
                period=period
            )
            
            self.session.add(indicator)
            await self.session.commit()
            await self.session.refresh(indicator)
            
            return indicator
            
        except IntegrityError:
            await self.session.rollback()
            # Indicator already exists for this timestamp
            return None
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to store indicator value", error=str(e))
            raise
    
    async def get_latest_indicator(self, symbol: str, indicator_type: str, period: int = 14) -> Optional[Indicator]:
        """Get the latest indicator value"""
        try:
            query = select(Indicator).where(
                and_(
                    Indicator.symbol == symbol,
                    Indicator.indicator_type == indicator_type,
                    Indicator.period == period
                )
            ).order_by(desc(Indicator.timestamp)).limit(1)
            
            result = await self.session.execute(query)
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error("Failed to get latest indicator", error=str(e))
            raise
    
    # Trading Signal Operations
    async def store_trading_signal(self, signal_data: Dict[str, Any]) -> TradingSignal:
        """Store a trading signal"""
        try:
            signal = TradingSignal(
                symbol=signal_data["symbol"],
                signal_type=signal_data["signal_type"],
                timestamp=signal_data["timestamp"],
                entry_price=Decimal(str(signal_data["entry_price"])),
                stop_loss=Decimal(str(signal_data["stop_loss"])),
                target=Decimal(str(signal_data["target"])),
                adx_value=Decimal(str(signal_data["adx_value"])),
                consolidation_box_id=signal_data.get("consolidation_box_id")
            )
            
            self.session.add(signal)
            await self.session.commit()
            await self.session.refresh(signal)
            
            logger.info(f"Stored trading signal: {signal.symbol} {signal.signal_type}")
            return signal
            
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to store trading signal", error=str(e))
            raise
    
    async def mark_signal_executed(self, signal_id: int, trade_id: uuid.UUID) -> bool:
        """Mark a signal as executed"""
        try:
            query = update(TradingSignal).where(
                TradingSignal.id == signal_id
            ).values(is_executed=True, trade_id=trade_id)
            
            result = await self.session.execute(query)
            await self.session.commit()
            
            return result.rowcount > 0
            
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to mark signal as executed", error=str(e))
            raise
    
    # System Event Operations
    async def log_system_event(self, event_type: str, message: str, 
                             details: Optional[Dict[str, Any]] = None, 
                             severity: str = "INFO") -> SystemEvent:
        """Log a system event"""
        try:
            event = SystemEvent(
                event_type=event_type,
                message=message,
                details=details,
                severity=severity
            )
            
            self.session.add(event)
            await self.session.commit()
            await self.session.refresh(event)
            
            return event
            
        except Exception as e:
            await self.session.rollback()
            logger.error("Failed to log system event", error=str(e))
            raise
    
    # Statistics and Analytics
    async def get_daily_stats(self, date: datetime) -> Dict[str, Any]:
        """Get daily trading statistics"""
        try:
            # Get trades for the specific date
            start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
            end_of_day = start_of_day + timedelta(days=1)
            
            query = select(Trade).where(
                and_(
                    Trade.entry_time >= start_of_day,
                    Trade.entry_time < end_of_day,
                    Trade.status == "CLOSED"
                )
            )
            
            result = await self.session.execute(query)
            trades = result.scalars().all()
            
            if not trades:
                return {"date": date.date(), "total_trades": 0}
            
            total_pnl = sum(float(trade.pnl or 0) for trade in trades)
            winning_trades = [t for t in trades if (t.pnl or 0) > 0]
            losing_trades = [t for t in trades if (t.pnl or 0) < 0]
            
            stats = {
                "date": date.date(),
                "total_trades": len(trades),
                "winning_trades": len(winning_trades),
                "losing_trades": len(losing_trades),
                "win_rate": len(winning_trades) / len(trades) * 100 if trades else 0,
                "total_pnl": total_pnl,
                "avg_pnl": total_pnl / len(trades) if trades else 0,
                "max_profit": max((float(t.pnl or 0) for t in trades), default=0),
                "max_loss": min((float(t.pnl or 0) for t in trades), default=0)
            }
            
            return stats
            
        except Exception as e:
            logger.error("Failed to get daily stats", error=str(e))
            raise