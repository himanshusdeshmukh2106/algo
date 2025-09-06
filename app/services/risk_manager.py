"""
Risk Management Service for the NIFTY 50 Trading System

This module implements comprehensive risk management including position sizing,
exposure limits, daily loss limits, and real-time risk monitoring.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from enum import Enum
from decimal import Decimal
from dataclasses import dataclass

from app.core.config import settings
from app.core.logging import get_logger
from app.database.connection import database_manager
from app.database.operations import DatabaseService

logger = get_logger(__name__)

class RiskLevel(Enum):
    """Risk level classifications"""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

@dataclass
class RiskMetrics:
    """Risk metrics data structure"""
    daily_pnl: float
    daily_loss_utilization: float  # Percentage of max daily loss used
    position_utilization: float    # Percentage of max positions used
    current_drawdown: float
    risk_level: RiskLevel
    timestamp: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "daily_pnl": self.daily_pnl,
            "daily_loss_utilization": self.daily_loss_utilization,
            "position_utilization": self.position_utilization,
            "current_drawdown": self.current_drawdown,
            "risk_level": self.risk_level.value,
            "timestamp": self.timestamp
        }

class PositionSizer:
    """Handles position sizing calculations"""
    
    def __init__(self):
        self.default_size = settings.trading.DEFAULT_POSITION_SIZE
        self.max_position_size = settings.trading.MAX_POSITION_SIZE
        self.risk_per_trade = settings.trading.RISK_PER_TRADE_PERCENT
    
    def calculate_position_size(self, entry_price: float, stop_loss: float, 
                              account_balance: float = 100000) -> int:
        """Calculate position size based on risk parameters"""
        try:
            # Calculate risk per share
            risk_per_share = abs(entry_price - stop_loss)
            
            if risk_per_share <= 0:
                return int(self.default_size / entry_price)
            
            # Calculate position size based on risk percentage
            risk_amount = account_balance * (self.risk_per_trade / 100)
            position_value = min(risk_amount / risk_per_share * entry_price, self.max_position_size)
            
            # Calculate quantity
            quantity = int(position_value / entry_price)
            
            return max(1, quantity)  # Minimum 1 unit
        
        except Exception as e:
            logger.error("Position size calculation failed", error=str(e))
            return int(self.default_size / entry_price)
    
    def validate_position_size(self, quantity: int, price: float) -> bool:
        """Validate if position size is within limits"""
        position_value = quantity * price
        return position_value <= self.max_position_size

class RiskMonitor:
    """Real-time risk monitoring"""
    
    def __init__(self):
        self.max_daily_loss = settings.trading.MAX_DAILY_LOSS
        self.max_positions = 10  # Could be configurable
        self.risk_thresholds = {
            RiskLevel.LOW: 0.25,      # 25% of limits
            RiskLevel.MEDIUM: 0.50,   # 50% of limits
            RiskLevel.HIGH: 0.75,     # 75% of limits
            RiskLevel.CRITICAL: 0.90  # 90% of limits
        }
    
    async def calculate_current_risk(self) -> RiskMetrics:
        """Calculate current risk metrics"""
        try:
            # Get daily statistics
            daily_stats = await self._get_daily_statistics()
            
            # Calculate daily loss utilization
            daily_pnl = daily_stats.get("daily_pnl", 0)
            loss_utilization = 0
            
            if daily_pnl < 0:
                loss_utilization = abs(daily_pnl) / self.max_daily_loss * 100
            
            # Calculate position utilization
            active_positions = daily_stats.get("active_positions", 0)
            position_utilization = active_positions / self.max_positions * 100
            
            # Calculate current drawdown (simplified)
            current_drawdown = max(0, -daily_pnl) / 100000 * 100  # Assuming 100k account
            
            # Determine risk level
            risk_level = self._determine_risk_level(loss_utilization, position_utilization)
            
            return RiskMetrics(
                daily_pnl=daily_pnl,
                daily_loss_utilization=loss_utilization,
                position_utilization=position_utilization,
                current_drawdown=current_drawdown,
                risk_level=risk_level,
                timestamp=datetime.now()
            )
        
        except Exception as e:
            logger.error("Risk calculation failed", error=str(e))
            return RiskMetrics(
                daily_pnl=0,
                daily_loss_utilization=0,
                position_utilization=0,
                current_drawdown=0,
                risk_level=RiskLevel.LOW,
                timestamp=datetime.now()
            )
    
    async def _get_daily_statistics(self) -> Dict[str, Any]:
        """Get daily trading statistics"""
        try:
            async with database_manager.get_session() as session:
                db_service = DatabaseService(session)
                today = datetime.now().date()
                
                # Get daily stats (this would need to be implemented in db_service)
                stats = await db_service.get_daily_stats(datetime.now())
                return stats
        
        except Exception as e:
            logger.error("Failed to get daily statistics", error=str(e))
            return {}
    
    def _determine_risk_level(self, loss_utilization: float, position_utilization: float) -> RiskLevel:
        """Determine overall risk level"""
        max_utilization = max(loss_utilization, position_utilization)
        
        if max_utilization >= self.risk_thresholds[RiskLevel.CRITICAL] * 100:
            return RiskLevel.CRITICAL
        elif max_utilization >= self.risk_thresholds[RiskLevel.HIGH] * 100:
            return RiskLevel.HIGH
        elif max_utilization >= self.risk_thresholds[RiskLevel.MEDIUM] * 100:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW
    
    def should_halt_trading(self, risk_metrics: RiskMetrics) -> bool:
        """Determine if trading should be halted"""
        # Halt if daily loss limit reached
        if abs(risk_metrics.daily_pnl) >= self.max_daily_loss:
            return True
        
        # Halt if risk level is critical
        if risk_metrics.risk_level == RiskLevel.CRITICAL:
            return True
        
        return False
    
    def can_open_new_position(self, risk_metrics: RiskMetrics) -> bool:
        """Check if new position can be opened"""
        # Don't open if at position limit
        if risk_metrics.position_utilization >= 100:
            return False
        
        # Don't open if daily loss limit reached
        if abs(risk_metrics.daily_pnl) >= self.max_daily_loss:
            return False
        
        # Don't open if risk level is critical
        if risk_metrics.risk_level == RiskLevel.CRITICAL:
            return False
        
        return True

class RiskManager:
    """Main risk management service"""
    
    def __init__(self):
        self.position_sizer = PositionSizer()
        self.risk_monitor = RiskMonitor()
        self.current_risk_metrics: Optional[RiskMetrics] = None
        self.risk_alerts: List[Dict[str, Any]] = []
        self.monitoring_active = False
        self.emergency_stop_active = False
    
    async def validate_new_trade(self, symbol: str, entry_price: float, 
                               stop_loss: float, quantity: int) -> Dict[str, Any]:
        """Validate a new trade against risk parameters"""
        try:
            # Get current risk metrics
            risk_metrics = await self.calculate_risk_metrics()
            
            validation_result = {
                "approved": False,
                "reasons": [],
                "risk_metrics": risk_metrics.to_dict(),
                "recommended_quantity": quantity
            }
            
            # Check if new positions are allowed
            if not self.risk_monitor.can_open_new_position(risk_metrics):
                validation_result["reasons"].append("Cannot open new position due to risk limits")
                return validation_result
            
            # Validate position size
            if not self.position_sizer.validate_position_size(quantity, entry_price):
                # Calculate recommended size
                recommended = self.position_sizer.calculate_position_size(entry_price, stop_loss)
                validation_result["recommended_quantity"] = recommended
                validation_result["reasons"].append(f"Position size too large, recommended: {recommended}")
                return validation_result
            
            # Check risk-reward ratio
            risk_amount = abs(entry_price - stop_loss) * quantity
            if risk_amount > self.position_sizer.max_position_size * 0.05:  # 5% max risk per trade
                validation_result["reasons"].append("Trade risk exceeds 5% limit")
                return validation_result
            
            # All checks passed
            validation_result["approved"] = True
            validation_result["reasons"].append("Trade approved")
            
            return validation_result
        
        except Exception as e:
            logger.error(f"Trade validation failed for {symbol}", error=str(e))
            return {
                "approved": False,
                "reasons": [f"Validation error: {str(e)}"],
                "risk_metrics": {},
                "recommended_quantity": 0
            }
    
    async def calculate_risk_metrics(self) -> RiskMetrics:
        """Calculate and cache current risk metrics"""
        try:
            self.current_risk_metrics = await self.risk_monitor.calculate_current_risk()
            
            # Check for risk alerts
            await self._check_risk_alerts()
            
            return self.current_risk_metrics
        
        except Exception as e:
            logger.error("Risk metrics calculation failed", error=str(e))
            return RiskMetrics(
                daily_pnl=0,
                daily_loss_utilization=0,
                position_utilization=0,
                current_drawdown=0,
                risk_level=RiskLevel.LOW,
                timestamp=datetime.now()
            )
    
    async def _check_risk_alerts(self) -> None:
        """Check for risk alerts and notifications"""
        if not self.current_risk_metrics:
            return
        
        risk = self.current_risk_metrics
        
        # Clear old alerts
        self.risk_alerts = []
        
        # Daily loss alerts
        if risk.daily_loss_utilization > 80:
            self.risk_alerts.append({
                "type": "DAILY_LOSS_WARNING",
                "message": f"Daily loss utilization at {risk.daily_loss_utilization:.1f}%",
                "severity": "HIGH",
                "timestamp": datetime.now()
            })
        
        # Position utilization alerts
        if risk.position_utilization > 80:
            self.risk_alerts.append({
                "type": "POSITION_LIMIT_WARNING",
                "message": f"Position utilization at {risk.position_utilization:.1f}%",
                "severity": "MEDIUM",
                "timestamp": datetime.now()
            })
        
        # Risk level alerts
        if risk.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]:
            self.risk_alerts.append({
                "type": "RISK_LEVEL_ALERT",
                "message": f"Risk level elevated to {risk.risk_level.value}",
                "severity": "HIGH" if risk.risk_level == RiskLevel.HIGH else "CRITICAL",
                "timestamp": datetime.now()
            })
    
    def should_halt_trading(self) -> bool:
        """Check if trading should be halted"""
        if not self.current_risk_metrics:
            return False
        
        return self.risk_monitor.should_halt_trading(self.current_risk_metrics)
    
    def get_risk_alerts(self) -> List[Dict[str, Any]]:
        """Get current risk alerts"""
        return self.risk_alerts.copy()
    
    def calculate_optimal_position_size(self, entry_price: float, stop_loss: float) -> int:
        """Calculate optimal position size for a trade"""
        return self.position_sizer.calculate_position_size(entry_price, stop_loss)
    
    async def get_risk_summary(self) -> Dict[str, Any]:
        """Get comprehensive risk summary"""
        risk_metrics = await self.calculate_risk_metrics()
        
        return {
            "risk_metrics": risk_metrics.to_dict(),
            "risk_alerts": self.get_risk_alerts(),
            "trading_halted": self.should_halt_trading(),
            "can_open_positions": self.risk_monitor.can_open_new_position(risk_metrics),
            "timestamp": datetime.now()
        }

# Global risk manager instance
risk_manager = RiskManager()