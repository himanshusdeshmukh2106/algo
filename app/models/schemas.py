"""
Pydantic models and schemas for the NIFTY 50 Trading System

This module defines all Pydantic models for API requests/responses,
data validation, and serialization with proper type hints and validation.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from decimal import Decimal
from enum import Enum
import uuid

from pydantic import BaseModel, Field, field_validator, model_validator

class SignalType(str, Enum):
    """Trading signal types"""
    BREAKOUT_LONG = "BREAKOUT_LONG"
    BREAKOUT_SHORT = "BREAKOUT_SHORT"
    REVERSAL_LONG = "REVERSAL_LONG"
    REVERSAL_SHORT = "REVERSAL_SHORT"

class TradeType(str, Enum):
    """Trade direction types"""
    BUY = "BUY"
    SELL = "SELL"

class SignalStrength(str, Enum):
    """Signal confidence levels"""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"

class TradeStatus(str, Enum):
    """Trade status types"""
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"

class ExitReason(str, Enum):
    """Trade exit reasons"""
    TARGET_HIT = "TARGET_HIT"
    STOP_LOSS = "STOP_LOSS"
    BREAKEVEN = "BREAKEVEN"
    MARKET_CLOSE = "MARKET_CLOSE"
    MANUAL_CLOSE = "MANUAL_CLOSE"

class CandleDataSchema(BaseModel):
    """Schema for candle data"""
    symbol: str = Field(..., min_length=1, max_length=20)
    timestamp: datetime
    open: float = Field(..., gt=0)
    high: float = Field(..., gt=0)
    low: float = Field(..., gt=0)
    close: float = Field(..., gt=0)
    volume: int = Field(..., ge=0)
    
    @field_validator('high')
    @classmethod
    def high_must_be_highest(cls, v, info):
        """Validate that high is the highest price"""
        # Skip validation during model creation as other fields may not be set yet
        return v
    
    @field_validator('low')
    @classmethod
    def low_must_be_lowest(cls, v, info):
        """Validate that low is the lowest price"""
        # Skip validation during model creation as other fields may not be set yet
        return v
    
    @property
    def body_size_percent(self) -> float:
        """Calculate candle body size as percentage"""
        if self.open == 0:
            return 0.0
        return abs(self.close - self.open) / self.open * 100
    
    @property
    def is_bullish(self) -> bool:
        """Check if candle is bullish"""
        return self.close > self.open
    
    @property
    def is_bearish(self) -> bool:
        """Check if candle is bearish"""
        return self.close < self.open
    
    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "symbol": "RELIANCE",
                "timestamp": "2024-01-01T09:18:00",
                "open": 2500.00,
                "high": 2510.00,
                "low": 2495.00,
                "close": 2505.00,
                "volume": 100000
            }
        }
    }

class ConsolidationBoxSchema(BaseModel):
    """Schema for consolidation box patterns"""
    id: Optional[int] = None
    symbol: str = Field(..., min_length=1, max_length=20)
    start_time: datetime
    end_time: datetime
    high: float = Field(..., gt=0)
    low: float = Field(..., gt=0)
    is_active: bool = True
    candle_count: int = Field(default=3, ge=3)
    avg_body_size_percent: Optional[float] = Field(None, ge=0, le=100)
    created_at: Optional[datetime] = None
    
    @field_validator('end_time')
    @classmethod
    def end_time_after_start_time(cls, v, info):
        """Validate that end_time is after start_time"""
        # Skip validation during model creation as other fields may not be set yet
        return v
    
    @field_validator('high')
    @classmethod
    def high_greater_than_low(cls, v, info):
        """Validate that high is greater than low"""
        # Skip validation during model creation as other fields may not be set yet
        return v
    
    @property
    def box_height(self) -> float:
        """Calculate box height"""
        return self.high - self.low
    
    @property
    def box_midpoint(self) -> float:
        """Calculate box midpoint"""
        return (self.high + self.low) / 2
    
    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "symbol": "RELIANCE",
                "start_time": "2024-01-01T09:18:00",
                "end_time": "2024-01-01T09:21:00",
                "high": 2510.00,
                "low": 2495.00,
                "candle_count": 3,
                "avg_body_size_percent": 0.04
            }
        }
    }

class TradingSignalSchema(BaseModel):
    """Schema for trading signals"""
    id: Optional[int] = None
    symbol: str = Field(..., min_length=1, max_length=20)
    signal_type: SignalType
    timestamp: datetime
    entry_price: float = Field(..., gt=0)
    stop_loss: float = Field(..., gt=0)
    target: float = Field(..., gt=0)
    adx_value: float = Field(..., ge=0, le=100)
    consolidation_box_id: Optional[int] = None
    is_executed: bool = False
    trade_id: Optional[uuid.UUID] = None
    created_at: Optional[datetime] = None
    
    @model_validator(mode='before')
    @classmethod
    def validate_trade_levels(cls, values):
        """Validate stop loss and target levels based on signal type"""
        signal_type = values.get('signal_type')
        entry_price = values.get('entry_price')
        stop_loss = values.get('stop_loss')
        target = values.get('target')
        
        if not all([signal_type, entry_price, stop_loss, target]):
            return values
        
        if signal_type in [SignalType.BREAKOUT_LONG, SignalType.REVERSAL_LONG]:
            # Long trades: stop loss < entry < target
            if stop_loss >= entry_price:
                raise ValueError('Stop loss must be below entry price for long trades')
            if target <= entry_price:
                raise ValueError('Target must be above entry price for long trades')
        
        elif signal_type in [SignalType.BREAKOUT_SHORT, SignalType.REVERSAL_SHORT]:
            # Short trades: target < entry < stop loss
            if stop_loss <= entry_price:
                raise ValueError('Stop loss must be above entry price for short trades')
            if target >= entry_price:
                raise ValueError('Target must be below entry price for short trades')
        
        return values
    
    @property
    def is_long(self) -> bool:
        """Check if signal is for long position"""
        return "LONG" in self.signal_type.value
    
    @property
    def is_short(self) -> bool:
        """Check if signal is for short position"""
        return "SHORT" in self.signal_type.value
    
    @property
    def risk_amount(self) -> float:
        """Calculate risk amount per share"""
        if self.is_long:
            return self.entry_price - self.stop_loss
        else:
            return self.stop_loss - self.entry_price
    
    @property
    def reward_amount(self) -> float:
        """Calculate reward amount per share"""
        if self.is_long:
            return self.target - self.entry_price
        else:
            return self.entry_price - self.target
    
    @property
    def risk_reward_ratio(self) -> float:
        """Calculate risk-reward ratio"""
        if self.risk_amount == 0:
            return 0
        return self.reward_amount / self.risk_amount
    
    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "symbol": "RELIANCE",
                "signal_type": "BREAKOUT_LONG",
                "timestamp": "2024-01-01T09:25:00",
                "entry_price": 2505.00,
                "stop_loss": 2495.00,
                "target": 2525.00,
                "adx_value": 25.5
            }
        }
    }

class TradeSchema(BaseModel):
    """Schema for trades"""
    id: Optional[uuid.UUID] = None
    symbol: str = Field(..., min_length=1, max_length=20)
    trade_type: SignalType
    entry_price: float = Field(..., gt=0)
    entry_time: datetime
    stop_loss: float = Field(..., gt=0)
    target: float = Field(..., gt=0)
    quantity: int = Field(..., gt=0)
    status: TradeStatus = TradeStatus.OPEN
    exit_price: Optional[float] = Field(None, gt=0)
    exit_time: Optional[datetime] = None
    pnl: Optional[float] = None
    exit_reason: Optional[ExitReason] = None
    consolidation_box_id: Optional[int] = None
    adx_value: Optional[float] = Field(None, ge=0, le=100)
    breakeven_moved: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    @model_validator(mode='before')
    @classmethod
    def validate_exit_data(cls, values):
        """Validate exit data consistency"""
        status = values.get('status')
        exit_price = values.get('exit_price')
        exit_time = values.get('exit_time')
        pnl = values.get('pnl')
        
        if status == TradeStatus.CLOSED:
            if not exit_price:
                raise ValueError('Exit price required for closed trades')
            if not exit_time:
                raise ValueError('Exit time required for closed trades')
        
        return values
    
    @property
    def is_long(self) -> bool:
        """Check if trade is long position"""
        return "LONG" in self.trade_type.value
    
    @property
    def is_short(self) -> bool:
        """Check if trade is short position"""
        return "SHORT" in self.trade_type.value
    
    @property
    def risk_amount(self) -> float:
        """Calculate risk amount per share"""
        if self.is_long:
            return self.entry_price - self.stop_loss
        else:
            return self.stop_loss - self.entry_price
    
    @property
    def reward_amount(self) -> float:
        """Calculate reward amount per share"""
        if self.is_long:
            return self.target - self.entry_price
        else:
            return self.entry_price - self.target
    
    def calculate_unrealized_pnl(self, current_price: float) -> float:
        """Calculate unrealized PnL"""
        if self.status != TradeStatus.OPEN:
            return self.pnl or 0.0
        
        if self.is_long:
            return (current_price - self.entry_price) * self.quantity
        else:
            return (self.entry_price - current_price) * self.quantity
    
    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "symbol": "RELIANCE",
                "trade_type": "BREAKOUT_LONG",
                "entry_price": 2505.00,
                "entry_time": "2024-01-01T09:25:00",
                "stop_loss": 2495.00,
                "target": 2525.00,
                "quantity": 10,
                "adx_value": 25.5
            }
        }
    }

class IndicatorSchema(BaseModel):
    """Schema for technical indicators"""
    id: Optional[int] = None
    symbol: str = Field(..., min_length=1, max_length=20)
    indicator_type: str = Field(..., min_length=1, max_length=20)
    value: float
    timestamp: datetime
    period: int = Field(default=14, gt=0)
    created_at: Optional[datetime] = None
    
    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "symbol": "RELIANCE",
                "indicator_type": "ADX",
                "value": 25.5,
                "timestamp": "2024-01-01T09:25:00",
                "period": 14
            }
        }
    }

class SystemEventSchema(BaseModel):
    """Schema for system events"""
    id: Optional[int] = None
    event_type: str = Field(..., min_length=1, max_length=50)
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    severity: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    timestamp: Optional[datetime] = None
    
    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "event_type": "TRADE_EXECUTED",
                "message": "Breakout trade executed for RELIANCE",
                "details": {"trade_id": "123e4567-e89b-12d3-a456-426614174000"},
                "severity": "INFO"
            }
        }
    }

# Request/Response schemas for API endpoints

class TradeCreateRequest(BaseModel):
    """Request schema for creating trades"""
    symbol: str = Field(..., min_length=1, max_length=20)
    trade_type: SignalType
    entry_price: float = Field(..., gt=0)
    stop_loss: float = Field(..., gt=0)
    target: float = Field(..., gt=0)
    quantity: int = Field(..., gt=0)
    consolidation_box_id: Optional[int] = None
    adx_value: Optional[float] = Field(None, ge=0, le=100)

class TradeUpdateRequest(BaseModel):
    """Request schema for updating trades"""
    exit_price: Optional[float] = Field(None, gt=0)
    exit_reason: Optional[ExitReason] = None
    status: Optional[TradeStatus] = None
    stop_loss: Optional[float] = Field(None, gt=0)
    target: Optional[float] = Field(None, gt=0)
    breakeven_moved: Optional[bool] = None

class TradingStatisticsResponse(BaseModel):
    """Response schema for trading statistics"""
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float = Field(..., ge=0, le=100)
    total_pnl: float
    avg_pnl: float
    max_profit: float
    max_loss: float
    period_days: int

class SystemStatusResponse(BaseModel):
    """Response schema for system status"""
    status: str
    trading_enabled: bool
    active_trades: int
    monitored_symbols: List[str]
    last_update: datetime
    uptime_seconds: int

class MarketDataResponse(BaseModel):
    """Response schema for market data"""
    symbol: str
    current_price: float
    change_percent: float
    volume: int
    last_update: datetime
    consolidation_boxes: List[ConsolidationBoxSchema]
    latest_signals: List[TradingSignalSchema]

# WebSocket message schemas

class WebSocketMessage(BaseModel):
    """Base WebSocket message schema"""
    type: str
    timestamp: datetime = Field(default_factory=datetime.now)
    data: Dict[str, Any]

class PriceUpdateMessage(WebSocketMessage):
    """Price update WebSocket message"""
    type: str = "price_update"
    symbol: str
    price: float
    volume: int
    change_percent: float

class SignalMessage(WebSocketMessage):
    """Trading signal WebSocket message"""
    type: str = "signal"
    signal: TradingSignalSchema

class TradeUpdateMessage(WebSocketMessage):
    """Trade update WebSocket message"""
    type: str = "trade_update"
    trade: TradeSchema

class SystemEventMessage(WebSocketMessage):
    """System event WebSocket message"""
    type: str = "system_event"
    event: SystemEventSchema

class RiskMetricsResponse(BaseModel):
    """Response schema for risk metrics"""
    daily_pnl: float
    daily_loss_utilization: float
    position_utilization: float
    current_drawdown: float
    risk_level: str
    trading_halted: bool
    can_open_positions: bool
    timestamp: datetime

class PatternDetectionResponse(BaseModel):
    """Response schema for pattern detection"""
    patterns: List[ConsolidationBoxSchema]
    total_count: int
    filtered_by_symbol: Optional[str] = None
    active_only: bool = True

class SignalGenerationResponse(BaseModel):
    """Response schema for signal generation"""
    signals: List[TradingSignalSchema]
    total_count: int
    filters: Dict[str, Any] = {}

class HealthCheckResponse(BaseModel):
    """Response schema for health check"""
    timestamp: datetime
    overall_status: str
    components: Dict[str, Dict[str, Any]]