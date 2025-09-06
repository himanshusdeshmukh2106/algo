"""
SQLAlchemy database models for the NIFTY 50 Trading System

This module defines all database models using SQLAlchemy ORM with proper
relationships, constraints, and validation.
"""

from datetime import datetime
from typing import Optional
from decimal import Decimal
import uuid

from sqlalchemy import Column, Integer, String, DECIMAL, TIMESTAMP, Boolean, Text, ForeignKey, BigInteger
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base

class CandleData(Base):
    """Model for storing 1-minute candle OHLCV data"""
    
    __tablename__ = "candles"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    timestamp = Column(TIMESTAMP, nullable=False, index=True)
    open = Column(DECIMAL(10, 2), nullable=False)
    high = Column(DECIMAL(10, 2), nullable=False)
    low = Column(DECIMAL(10, 2), nullable=False)
    close = Column(DECIMAL(10, 2), nullable=False)
    volume = Column(BigInteger, nullable=False)
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    
    def __repr__(self):
        return f"<CandleData(symbol={self.symbol}, timestamp={self.timestamp}, close={self.close})>"
    
    @property
    def body_size_percent(self) -> float:
        """Calculate candle body size as percentage"""
        if self.open == 0:
            return 0.0
        return abs(float(self.close - self.open)) / float(self.open) * 100

class ConsolidationBox(Base):
    """Model for storing consolidation box patterns"""
    
    __tablename__ = "consolidation_boxes"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    start_time = Column(TIMESTAMP, nullable=False)
    end_time = Column(TIMESTAMP, nullable=False)
    high = Column(DECIMAL(10, 2), nullable=False)
    low = Column(DECIMAL(10, 2), nullable=False)
    is_active = Column(Boolean, default=True, index=True)
    candle_count = Column(Integer, default=3)
    avg_body_size_percent = Column(DECIMAL(8, 4))
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    
    # Relationships
    trades = relationship("Trade", back_populates="consolidation_box")
    signals = relationship("TradingSignal", back_populates="consolidation_box")
    
    def __repr__(self):
        return f"<ConsolidationBox(symbol={self.symbol}, high={self.high}, low={self.low})>"
    
    @property
    def box_height(self) -> float:
        """Calculate box height"""
        return float(self.high - self.low)
    
    @property
    def box_midpoint(self) -> float:
        """Calculate box midpoint price"""
        return float((self.high + self.low) / 2)

class Trade(Base):
    """Model for storing trade information"""
    
    __tablename__ = "trades"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    trade_type = Column(String(20), nullable=False)  # BREAKOUT_LONG, BREAKOUT_SHORT, etc.
    entry_price = Column(DECIMAL(10, 2), nullable=False)
    entry_time = Column(TIMESTAMP, nullable=False, index=True)
    stop_loss = Column(DECIMAL(10, 2), nullable=False)
    target = Column(DECIMAL(10, 2), nullable=False)
    quantity = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="OPEN", index=True)
    exit_price = Column(DECIMAL(10, 2))
    exit_time = Column(TIMESTAMP)
    pnl = Column(DECIMAL(10, 2))
    exit_reason = Column(String(50))
    consolidation_box_id = Column(Integer, ForeignKey("consolidation_boxes.id"))
    adx_value = Column(DECIMAL(8, 4))
    breakeven_moved = Column(Boolean, default=False)
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    updated_at = Column(TIMESTAMP, default=func.current_timestamp(), onupdate=func.current_timestamp())
    
    # Relationships
    consolidation_box = relationship("ConsolidationBox", back_populates="trades")
    
    def __repr__(self):
        return f"<Trade(symbol={self.symbol}, type={self.trade_type}, status={self.status})>"
    
    @property
    def is_long(self) -> bool:
        """Check if trade is long position"""
        return "LONG" in self.trade_type
    
    @property
    def is_short(self) -> bool:
        """Check if trade is short position"""
        return "SHORT" in self.trade_type
    
    @property
    def risk_amount(self) -> float:
        """Calculate risk amount per share"""
        if self.is_long:
            return float(self.entry_price - self.stop_loss)
        else:
            return float(self.stop_loss - self.entry_price)
    
    @property
    def reward_amount(self) -> float:
        """Calculate reward amount per share"""
        if self.is_long:
            return float(self.target - self.entry_price)
        else:
            return float(self.entry_price - self.target)
    
    def calculate_unrealized_pnl(self, current_price: float) -> float:
        """Calculate unrealized PnL based on current price"""
        if self.status != "OPEN":
            return float(self.pnl or 0)
        
        if self.is_long:
            return (current_price - float(self.entry_price)) * self.quantity
        else:
            return (float(self.entry_price) - current_price) * self.quantity

class Indicator(Base):
    """Model for storing technical indicator values"""
    
    __tablename__ = "indicators"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    indicator_type = Column(String(20), nullable=False, index=True)
    value = Column(DECIMAL(10, 4), nullable=False)
    timestamp = Column(TIMESTAMP, nullable=False, index=True)
    period = Column(Integer, default=14)
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    
    def __repr__(self):
        return f"<Indicator(symbol={self.symbol}, type={self.indicator_type}, value={self.value})>"

class TradingSignal(Base):
    """Model for storing trading signals"""
    
    __tablename__ = "trading_signals"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    signal_type = Column(String(30), nullable=False)
    timestamp = Column(TIMESTAMP, nullable=False, index=True)
    entry_price = Column(DECIMAL(10, 2), nullable=False)
    stop_loss = Column(DECIMAL(10, 2), nullable=False)
    target = Column(DECIMAL(10, 2), nullable=False)
    adx_value = Column(DECIMAL(8, 4), nullable=False)
    consolidation_box_id = Column(Integer, ForeignKey("consolidation_boxes.id"))
    is_executed = Column(Boolean, default=False, index=True)
    trade_id = Column(UUID(as_uuid=True), ForeignKey("trades.id"))
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    
    # Relationships
    consolidation_box = relationship("ConsolidationBox", back_populates="signals")
    
    def __repr__(self):
        return f"<TradingSignal(symbol={self.symbol}, type={self.signal_type}, executed={self.is_executed})>"

class SystemEvent(Base):
    """Model for storing system events and logs"""
    
    __tablename__ = "system_events"
    
    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(50), nullable=False, index=True)
    message = Column(Text)
    details = Column(JSONB)
    severity = Column(String(20), default="INFO", index=True)
    timestamp = Column(TIMESTAMP, default=func.current_timestamp(), index=True)
    
    def __repr__(self):
        return f"<SystemEvent(type={self.event_type}, severity={self.severity})>""""
SQLAlchemy database models for the NIFTY 50 Trading System

This module defines all database models using SQLAlchemy ORM for
type-safe database operations and relationships.
"""

from datetime import datetime
from typing import Optional
from decimal import Decimal
import uuid

from sqlalchemy import Column, Integer, String, DECIMAL, TIMESTAMP, Boolean, Text, ForeignKey, BigInteger
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.connection import Base

class CandleData(Base):
    """Model for storing 1-minute OHLCV candle data"""
    
    __tablename__ = "candles"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    timestamp = Column(TIMESTAMP, nullable=False, index=True)
    open = Column(DECIMAL(10, 2), nullable=False)
    high = Column(DECIMAL(10, 2), nullable=False)
    low = Column(DECIMAL(10, 2), nullable=False)
    close = Column(DECIMAL(10, 2), nullable=False)
    volume = Column(BigInteger, nullable=False)
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    
    def __repr__(self):
        return f"<CandleData(symbol={self.symbol}, timestamp={self.timestamp}, close={self.close})>"
    
    @property
    def body_size_percent(self) -> float:
        """Calculate candle body size as percentage"""
        if self.open == 0:
            return 0.0
        return abs(float(self.close - self.open)) / float(self.open) * 100

class ConsolidationBox(Base):
    """Model for storing consolidation box patterns"""
    
    __tablename__ = "consolidation_boxes"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    start_time = Column(TIMESTAMP, nullable=False)
    end_time = Column(TIMESTAMP, nullable=False)
    high = Column(DECIMAL(10, 2), nullable=False)
    low = Column(DECIMAL(10, 2), nullable=False)
    is_active = Column(Boolean, default=True, index=True)
    candle_count = Column(Integer, default=3)
    avg_body_size_percent = Column(DECIMAL(8, 4))
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    
    # Relationships
    trades = relationship("Trade", back_populates="consolidation_box")
    signals = relationship("TradingSignal", back_populates="consolidation_box")
    
    def __repr__(self):
        return f"<ConsolidationBox(symbol={self.symbol}, high={self.high}, low={self.low})>"
    
    @property
    def box_height(self) -> Decimal:
        """Calculate box height"""
        return self.high - self.low
    
    @property
    def box_midpoint(self) -> Decimal:
        """Calculate box midpoint price"""
        return (self.high + self.low) / 2

class Trade(Base):
    """Model for storing trade information"""
    
    __tablename__ = "trades"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    trade_type = Column(String(20), nullable=False)  # BREAKOUT_LONG, BREAKOUT_SHORT, etc.
    entry_price = Column(DECIMAL(10, 2), nullable=False)
    entry_time = Column(TIMESTAMP, nullable=False, index=True)
    stop_loss = Column(DECIMAL(10, 2), nullable=False)
    target = Column(DECIMAL(10, 2), nullable=False)
    quantity = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="OPEN", index=True)
    exit_price = Column(DECIMAL(10, 2))
    exit_time = Column(TIMESTAMP)
    pnl = Column(DECIMAL(10, 2))
    exit_reason = Column(String(50))
    consolidation_box_id = Column(Integer, ForeignKey("consolidation_boxes.id"))
    adx_value = Column(DECIMAL(8, 4))
    breakeven_moved = Column(Boolean, default=False)
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    updated_at = Column(TIMESTAMP, default=func.current_timestamp(), onupdate=func.current_timestamp())
    
    # Relationships
    consolidation_box = relationship("ConsolidationBox", back_populates="trades")
    
    def __repr__(self):
        return f"<Trade(symbol={self.symbol}, type={self.trade_type}, status={self.status})>"
    
    @property
    def is_long(self) -> bool:
        """Check if trade is long position"""
        return "LONG" in self.trade_type
    
    @property
    def is_short(self) -> bool:
        """Check if trade is short position"""
        return "SHORT" in self.trade_type
    
    @property
    def risk_amount(self) -> Decimal:
        """Calculate risk amount per share"""
        if self.is_long:
            return self.entry_price - self.stop_loss
        else:
            return self.stop_loss - self.entry_price
    
    @property
    def reward_amount(self) -> Decimal:
        """Calculate reward amount per share"""
        if self.is_long:
            return self.target - self.entry_price
        else:
            return self.entry_price - self.target
    
    def calculate_unrealized_pnl(self, current_price: Decimal) -> Decimal:
        """Calculate unrealized PnL based on current price"""
        if self.is_long:
            return (current_price - self.entry_price) * self.quantity
        else:
            return (self.entry_price - current_price) * self.quantity

class Indicator(Base):
    """Model for storing technical indicator values"""
    
    __tablename__ = "indicators"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    indicator_type = Column(String(20), nullable=False, index=True)  # ADX, RSI, etc.
    value = Column(DECIMAL(10, 4), nullable=False)
    timestamp = Column(TIMESTAMP, nullable=False, index=True)
    period = Column(Integer, default=14)
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    
    def __repr__(self):
        return f"<Indicator(symbol={self.symbol}, type={self.indicator_type}, value={self.value})>"

class TradingSignal(Base):
    """Model for storing trading signals"""
    
    __tablename__ = "trading_signals"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    signal_type = Column(String(30), nullable=False)  # BREAKOUT_LONG, REVERSAL_SHORT, etc.
    timestamp = Column(TIMESTAMP, nullable=False, index=True)
    entry_price = Column(DECIMAL(10, 2), nullable=False)
    stop_loss = Column(DECIMAL(10, 2), nullable=False)
    target = Column(DECIMAL(10, 2), nullable=False)
    adx_value = Column(DECIMAL(8, 4), nullable=False)
    consolidation_box_id = Column(Integer, ForeignKey("consolidation_boxes.id"))
    is_executed = Column(Boolean, default=False, index=True)
    trade_id = Column(UUID(as_uuid=True), ForeignKey("trades.id"))
    created_at = Column(TIMESTAMP, default=func.current_timestamp())
    
    # Relationships
    consolidation_box = relationship("ConsolidationBox", back_populates="signals")
    
    def __repr__(self):
        return f"<TradingSignal(symbol={self.symbol}, type={self.signal_type}, executed={self.is_executed})>"

class SystemEvent(Base):
    """Model for storing system events and logs"""
    
    __tablename__ = "system_events"
    
    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(50), nullable=False, index=True)
    message = Column(Text)
    details = Column(JSONB)
    severity = Column(String(20), default="INFO", index=True)
    timestamp = Column(TIMESTAMP, default=func.current_timestamp(), index=True)
    
    def __repr__(self):
        return f"<SystemEvent(type={self.event_type}, severity={self.severity})>"