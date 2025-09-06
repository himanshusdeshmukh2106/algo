"""
Pattern Lifecycle Management for the NIFTY 50 Trading System

This module manages the lifecycle of consolidation patterns including
activation, deactivation, expiry, and pattern state transitions.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any
from enum import Enum
from dataclasses import dataclass, field
import uuid

from app.core.config import settings
from app.core.logging import get_logger
from app.services.pattern_detection import ConsolidationPattern, pattern_manager
from app.database.operations import db_service
from app.models.schemas import CandleDataSchema

logger = get_logger(__name__)

class PatternState(Enum):
    """Pattern lifecycle states"""
    DETECTED = "DETECTED"           # Pattern just detected
    ACTIVE = "ACTIVE"               # Pattern is active and monitoring for breakouts
    BREAKOUT_UP = "BREAKOUT_UP"     # Price broke above the box
    BREAKOUT_DOWN = "BREAKOUT_DOWN" # Price broke below the box
    EXPIRED = "EXPIRED"             # Pattern expired due to time
    INVALIDATED = "INVALIDATED"     # Pattern invalidated due to conditions
    COMPLETED = "COMPLETED"         # Pattern completed (trade executed)

class PatternEvent(Enum):
    """Pattern lifecycle events"""
    PATTERN_DETECTED = "PATTERN_DETECTED"
    PATTERN_ACTIVATED = "PATTERN_ACTIVATED"
    BREAKOUT_OCCURRED = "BREAKOUT_OCCURRED"
    PATTERN_EXPIRED = "PATTERN_EXPIRED"
    PATTERN_INVALIDATED = "PATTERN_INVALIDATED"
    TRADE_EXECUTED = "TRADE_EXECUTED"

@dataclass
class PatternLifecycleData:
    """Extended pattern data with lifecycle information"""
    pattern_id: str
    pattern: ConsolidationPattern
    state: PatternState
    created_at: datetime
    last_updated: datetime
    expiry_time: datetime
    breakout_price: Optional[float] = None
    breakout_time: Optional[datetime] = None
    breakout_direction: Optional[str] = None
    trade_executed: bool = False
    trade_id: Optional[str] = None
    invalidation_reason: Optional[str] = None
    event_history: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_event(self, event: PatternEvent, details: Dict[str, Any] = None):
        """Add event to pattern history"""
        event_data = {
            "event": event.value,
            "timestamp": datetime.now(),
            "details": details or {}
        }
        self.event_history.append(event_data)
        self.last_updated = datetime.now()
    
    def is_expired(self) -> bool:
        """Check if pattern has expired"""
        return datetime.now() > self.expiry_time
    
    def is_active(self) -> bool:
        """Check if pattern is in active state"""
        return self.state == PatternState.ACTIVE and not self.is_expired()
    
    def get_age_minutes(self) -> int:
        """Get pattern age in minutes"""
        return int((datetime.now() - self.created_at).total_seconds() / 60)

class PatternLifecycleManager:
    """Manages pattern lifecycle and state transitions"""
    
    def __init__(self):
        self.active_patterns: Dict[str, PatternLifecycleData] = {}
        self.pattern_subscribers: Dict[str, List[callable]] = {}
        self.lifecycle_tasks: Dict[str, asyncio.Task] = {}
        self.monitoring_active = False
        
        # Configuration
        self.pattern_expiry_minutes = 60  # Patterns expire after 1 hour
        self.breakout_confirmation_seconds = 30  # Wait 30s to confirm breakout
        self.max_active_patterns_per_symbol = 3
    
    async def register_pattern(self, pattern: ConsolidationPattern) -> str:
        """Register a new consolidation pattern for lifecycle management"""
        try:
            pattern_id = str(uuid.uuid4())
            expiry_time = datetime.now() + timedelta(minutes=self.pattern_expiry_minutes)
            
            lifecycle_data = PatternLifecycleData(
                pattern_id=pattern_id,
                pattern=pattern,
                state=PatternState.DETECTED,
                created_at=datetime.now(),
                last_updated=datetime.now(),
                expiry_time=expiry_time
            )
            
            # Add initial event
            lifecycle_data.add_event(PatternEvent.PATTERN_DETECTED, {
                "symbol": pattern.symbol,
                "confidence": pattern.confidence_score,
                "box_high": pattern.high,
                "box_low": pattern.low
            })
            
            # Store in active patterns
            self.active_patterns[pattern_id] = lifecycle_data
            
            # Activate pattern if it meets criteria
            await self._activate_pattern(pattern_id)
            
            # Start monitoring task
            if not self.monitoring_active:
                await self.start_monitoring()
            
            logger.info(f"Registered pattern {pattern_id} for {pattern.symbol}")
            return pattern_id
        
        except Exception as e:
            logger.error(f"Failed to register pattern for {pattern.symbol}", error=str(e))
            return ""
    
    async def _activate_pattern(self, pattern_id: str) -> bool:
        """Activate a detected pattern"""
        try:
            if pattern_id not in self.active_patterns:
                return False
            
            lifecycle_data = self.active_patterns[pattern_id]
            pattern = lifecycle_data.pattern
            
            # Check if we have too many active patterns for this symbol
            symbol_patterns = [
                p for p in self.active_patterns.values()
                if p.pattern.symbol == pattern.symbol and p.state == PatternState.ACTIVE
            ]
            
            if len(symbol_patterns) >= self.max_active_patterns_per_symbol:
                logger.info(f"Too many active patterns for {pattern.symbol}, skipping activation")
                return False
            
            # Check if pattern is still valid (not too old)
            if lifecycle_data.get_age_minutes() > 10:  # Don't activate patterns older than 10 minutes
                await self._invalidate_pattern(pattern_id, "Pattern too old for activation")
                return False
            
            # Activate the pattern
            lifecycle_data.state = PatternState.ACTIVE
            lifecycle_data.add_event(PatternEvent.PATTERN_ACTIVATED, {
                "activation_time": datetime.now()
            })
            
            # Store in database
            box_id = await pattern_manager.store_consolidation_pattern(pattern)
            if box_id:
                lifecycle_data.add_event(PatternEvent.PATTERN_ACTIVATED, {
                    "database_id": box_id
                })
            
            # Notify subscribers
            await self._notify_subscribers(pattern.symbol, PatternEvent.PATTERN_ACTIVATED, lifecycle_data)
            
            logger.info(f"Activated pattern {pattern_id} for {pattern.symbol}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to activate pattern {pattern_id}", error=str(e))
            return False
    
    async def _invalidate_pattern(self, pattern_id: str, reason: str) -> bool:
        """Invalidate a pattern"""
        try:
            if pattern_id not in self.active_patterns:
                return False
            
            lifecycle_data = self.active_patterns[pattern_id]
            lifecycle_data.state = PatternState.INVALIDATED
            lifecycle_data.invalidation_reason = reason
            lifecycle_data.add_event(PatternEvent.PATTERN_INVALIDATED, {
                "reason": reason
            })
            
            # Notify subscribers
            await self._notify_subscribers(
                lifecycle_data.pattern.symbol,
                PatternEvent.PATTERN_INVALIDATED,
                lifecycle_data
            )
            
            logger.info(f"Invalidated pattern {pattern_id}: {reason}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to invalidate pattern {pattern_id}", error=str(e))
            return False
    
    async def check_pattern_breakout(self, pattern_id: str, current_price: float) -> Optional[Dict[str, Any]]:
        """Check if pattern has broken out"""
        try:
            if pattern_id not in self.active_patterns:
                return None
            
            lifecycle_data = self.active_patterns[pattern_id]
            
            if lifecycle_data.state != PatternState.ACTIVE:
                return None
            
            pattern = lifecycle_data.pattern
            breakout_info = await pattern_manager.validate_pattern_breakout(pattern, current_price)
            
            if breakout_info.get("is_breakout"):
                # Record breakout
                direction = breakout_info["breakout_direction"]
                lifecycle_data.breakout_price = current_price
                lifecycle_data.breakout_time = datetime.now()
                lifecycle_data.breakout_direction = direction
                
                # Update state
                if direction == "UP":
                    lifecycle_data.state = PatternState.BREAKOUT_UP
                else:
                    lifecycle_data.state = PatternState.BREAKOUT_DOWN
                
                # Add event
                lifecycle_data.add_event(PatternEvent.BREAKOUT_OCCURRED, {
                    "breakout_price": current_price,
                    "direction": direction,
                    "strength": breakout_info["breakout_strength"]
                })
                
                # Notify subscribers
                await self._notify_subscribers(
                    pattern.symbol,
                    PatternEvent.BREAKOUT_OCCURRED,
                    lifecycle_data
                )
                
                logger.info(f"Breakout detected for pattern {pattern_id}: {direction} at {current_price}")
                return breakout_info
            
            return None
        
        except Exception as e:
            logger.error(f"Failed to check breakout for pattern {pattern_id}", error=str(e))
            return None
    
    async def mark_trade_executed(self, pattern_id: str, trade_id: str) -> bool:
        """Mark that a trade has been executed for this pattern"""
        try:
            if pattern_id not in self.active_patterns:
                return False
            
            lifecycle_data = self.active_patterns[pattern_id]
            lifecycle_data.trade_executed = True
            lifecycle_data.trade_id = trade_id
            lifecycle_data.state = PatternState.COMPLETED
            
            lifecycle_data.add_event(PatternEvent.TRADE_EXECUTED, {
                "trade_id": trade_id
            })
            
            logger.info(f"Marked trade executed for pattern {pattern_id}: {trade_id}")
            return True
        
        except Exception as e:
            logger.error(f"Failed to mark trade executed for pattern {pattern_id}", error=str(e))
            return False
    
    async def start_monitoring(self) -> None:
        """Start pattern lifecycle monitoring"""
        if self.monitoring_active:
            return
        
        self.monitoring_active = True
        logger.info("Starting pattern lifecycle monitoring")
        
        # Start monitoring task
        monitor_task = asyncio.create_task(self._monitoring_loop())
        self.lifecycle_tasks["monitor"] = monitor_task
    
    def stop_monitoring(self) -> None:
        """Stop pattern lifecycle monitoring"""
        self.monitoring_active = False
        
        # Cancel monitoring tasks
        for task_name, task in self.lifecycle_tasks.items():
            if not task.done():
                task.cancel()
        
        self.lifecycle_tasks.clear()
        logger.info("Stopped pattern lifecycle monitoring")
    
    async def _monitoring_loop(self) -> None:
        """Main monitoring loop for pattern lifecycle"""
        try:
            while self.monitoring_active:
                await self._check_pattern_expiry()
                await self._cleanup_completed_patterns()
                await asyncio.sleep(30)  # Check every 30 seconds
        
        except Exception as e:
            logger.error("Pattern monitoring loop failed", error=str(e))
        finally:
            self.monitoring_active = False
    
    async def _check_pattern_expiry(self) -> None:
        """Check for expired patterns"""
        expired_patterns = []
        
        for pattern_id, lifecycle_data in self.active_patterns.items():
            if lifecycle_data.is_expired() and lifecycle_data.state in [PatternState.ACTIVE, PatternState.DETECTED]:
                expired_patterns.append(pattern_id)
        
        for pattern_id in expired_patterns:
            lifecycle_data = self.active_patterns[pattern_id]
            lifecycle_data.state = PatternState.EXPIRED
            lifecycle_data.add_event(PatternEvent.PATTERN_EXPIRED, {
                "expiry_time": datetime.now()
            })
            
            # Notify subscribers
            await self._notify_subscribers(
                lifecycle_data.pattern.symbol,
                PatternEvent.PATTERN_EXPIRED,
                lifecycle_data
            )
            
            logger.info(f"Pattern {pattern_id} expired")
    
    async def _cleanup_completed_patterns(self) -> None:
        """Clean up completed and expired patterns"""
        cleanup_states = [PatternState.COMPLETED, PatternState.EXPIRED, PatternState.INVALIDATED]
        cutoff_time = datetime.now() - timedelta(hours=2)  # Keep for 2 hours after completion
        
        patterns_to_remove = []
        
        for pattern_id, lifecycle_data in self.active_patterns.items():
            if (lifecycle_data.state in cleanup_states and 
                lifecycle_data.last_updated < cutoff_time):
                patterns_to_remove.append(pattern_id)
        
        for pattern_id in patterns_to_remove:
            del self.active_patterns[pattern_id]
            logger.debug(f"Cleaned up pattern {pattern_id}")
    
    def subscribe_to_pattern_events(self, symbol: str, callback: callable) -> None:
        """Subscribe to pattern events for a symbol"""
        if symbol not in self.pattern_subscribers:
            self.pattern_subscribers[symbol] = []
        
        self.pattern_subscribers[symbol].append(callback)
        logger.info(f"Added pattern event subscriber for {symbol}")
    
    def unsubscribe_from_pattern_events(self, symbol: str, callback: callable) -> None:
        """Unsubscribe from pattern events"""
        if symbol in self.pattern_subscribers:
            try:
                self.pattern_subscribers[symbol].remove(callback)
                if not self.pattern_subscribers[symbol]:
                    del self.pattern_subscribers[symbol]
                logger.info(f"Removed pattern event subscriber for {symbol}")
            except ValueError:
                pass
    
    async def _notify_subscribers(self, symbol: str, event: PatternEvent, 
                                lifecycle_data: PatternLifecycleData) -> None:
        """Notify subscribers of pattern events"""
        if symbol not in self.pattern_subscribers:
            return
        
        for callback in self.pattern_subscribers[symbol]:
            try:
                await callback(event, lifecycle_data)
            except Exception as e:
                logger.error(f"Pattern event callback failed for {symbol}", error=str(e))
    
    def get_active_patterns(self, symbol: str = None) -> Dict[str, PatternLifecycleData]:
        """Get active patterns"""
        if symbol:
            return {
                pid: data for pid, data in self.active_patterns.items()
                if data.pattern.symbol == symbol and data.is_active()
            }
        
        return {
            pid: data for pid, data in self.active_patterns.items()
            if data.is_active()
        }
    
    def get_pattern_by_id(self, pattern_id: str) -> Optional[PatternLifecycleData]:
        """Get pattern by ID"""
        return self.active_patterns.get(pattern_id)
    
    def get_patterns_by_state(self, state: PatternState) -> Dict[str, PatternLifecycleData]:
        """Get patterns by state"""
        return {
            pid: data for pid, data in self.active_patterns.items()
            if data.state == state
        }
    
    def get_breakout_patterns(self, symbol: str = None) -> Dict[str, PatternLifecycleData]:
        """Get patterns that have broken out"""
        breakout_states = [PatternState.BREAKOUT_UP, PatternState.BREAKOUT_DOWN]
        patterns = {
            pid: data for pid, data in self.active_patterns.items()
            if data.state in breakout_states
        }
        
        if symbol:
            patterns = {
                pid: data for pid, data in patterns.items()
                if data.pattern.symbol == symbol
            }
        
        return patterns
    
    def get_lifecycle_statistics(self) -> Dict[str, Any]:
        """Get pattern lifecycle statistics"""
        state_counts = {}
        for state in PatternState:
            state_counts[state.value] = len(self.get_patterns_by_state(state))
        
        total_patterns = len(self.active_patterns)
        active_patterns = len(self.get_active_patterns())
        
        # Calculate average pattern age
        avg_age_minutes = 0
        if self.active_patterns:
            total_age = sum(data.get_age_minutes() for data in self.active_patterns.values())
            avg_age_minutes = total_age / len(self.active_patterns)
        
        return {
            "total_patterns": total_patterns,
            "active_patterns": active_patterns,
            "state_distribution": state_counts,
            "average_age_minutes": avg_age_minutes,
            "monitoring_active": self.monitoring_active,
            "subscribers_count": sum(len(subs) for subs in self.pattern_subscribers.values()),
            "timestamp": datetime.now()
        }

# Global pattern lifecycle manager instance
pattern_lifecycle_manager = PatternLifecycleManager()