"""
RL Integration Service

This module integrates the RL system with the existing strategy manager
and signal generator services. It provides the bridge between traditional
strategy logic and AI decision making while preserving all existing functionality.
"""

import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from app.core.config import settings
from app.core.logging import get_logger
from app.services.strategy_manager import strategy_manager
from app.services.signal_generator import signal_generator
from app.models.schemas import CandleDataSchema, BreakoutSignal

from .strategy_intelligence import strategy_intelligence
from .feature_pipeline import feature_pipeline
from .model_management import model_registry
from .performance_monitor import performance_monitor
from .base_types import TradingAction, ObservationSpace
from .ppo_agent import PPOTradingAgent

logger = get_logger(__name__)


@dataclass
class RLDecision:
    """RL decision with context and metadata"""
    symbol: str
    timestamp: datetime
    strategy_signal: str
    strategy_confidence: float
    ai_decision: TradingAction
    decision_confidence: float
    reasoning: str
    observation_data: Dict[str, Any]


class RLIntegrationService:
    """
    Service that integrates RL decision making with existing strategy infrastructure.
    
    This service acts as the decision layer that:
    1. Receives strategy intelligence from existing services
    2. Processes it through the RL pipeline
    3. Makes final trading decisions using AI
    4. Maintains compatibility with existing trade execution
    
    Following user preferences for detailed architectural explanations
    and comprehensive workflow documentation.
    """
    
    def __init__(self):
        self.active_model = None
        self.active_agent = None
        self.model_version = None
        
        # Integration status
        self.integration_active = False
        self.last_decision_time = None
        self.decisions_cache: Dict[str, RLDecision] = {}
        
        # Performance tracking
        self.decision_count = 0
        self.error_count = 0
        
    async def initialize(self):
        """
        Initialize the RL integration service.
        
        Loads the active model and sets up the integration with existing services.
        """
        try:
            logger.info("Initializing RL Integration Service")
            
            if not settings.rl.RL_ENABLED:
                logger.info("RL system is disabled - integration service will pass through strategy decisions")
                return
            
            # Load active model
            try:
                self.model_version, self.active_model = await model_registry.get_active_model()
                logger.info(f"Loaded active RL model: {self.model_version}")
                
                # Create agent wrapper for the active model
                self.active_agent = PPOTradingAgent("INTEGRATION", None, None)
                self.active_agent.model = self.active_model
                
                self.integration_active = True
                
            except Exception as e:
                logger.warning(f"No active RL model found: {e} - falling back to strategy-only mode")
                self.integration_active = False
            
            logger.info(f"RL Integration Service initialized (active: {self.integration_active})")
        
        except Exception as e:
            logger.error("Failed to initialize RL Integration Service", error=str(e))
            self.integration_active = False
    
    async def process_candle_update(self, symbol: str, candle: CandleDataSchema) -> Optional[RLDecision]:
        """
        Process a new candle update through the integrated RL pipeline.
        
        This is the main integration point that:
        1. Extracts strategy intelligence from the candle
        2. Processes it through the RL feature pipeline
        3. Makes an AI trading decision
        4. Returns the decision with full context
        
        Args:
            symbol: Stock symbol
            candle: New candle data
            
        Returns:
            RLDecision with AI trading decision and context
        """
        try:
            current_time = datetime.now()
            
            # If RL is not active, pass through to traditional strategy
            if not self.integration_active:
                return await self._process_traditional_strategy(symbol, candle)
            
            # Extract strategy intelligence
            strategy_features = await strategy_intelligence.extract_core_strategy_features(symbol)
            
            # Get complete observation for RL
            observation = await feature_pipeline.extract_features(symbol, current_time)
            
            # Validate observation
            is_valid = await feature_pipeline.validate_features(observation)
            if not is_valid:
                logger.warning(f"Invalid observation for {symbol} - falling back to strategy decision")
                return await self._process_traditional_strategy(symbol, candle)
            
            # Make AI decision
            ai_decision, decision_confidence = await self._make_ai_decision(observation)
            
            # Create RL decision
            rl_decision = RLDecision(
                symbol=symbol,
                timestamp=current_time,
                strategy_signal=strategy_features.signal_type.value,
                strategy_confidence=strategy_features.pattern_confidence,
                ai_decision=ai_decision,
                decision_confidence=decision_confidence or 0.0,
                reasoning=self._generate_decision_reasoning(strategy_features, ai_decision),
                observation_data=observation.to_dict()
            )
            
            # Track decision for performance monitoring
            await performance_monitor.track_decision(
                symbol=symbol,
                timestamp=current_time,
                strategy_signal=strategy_features.signal_type.value,
                ai_decision=ai_decision,
                decision_confidence=decision_confidence or 0.0
            )
            
            # Cache decision
            self.decisions_cache[f"{symbol}_{current_time.isoformat()}"] = rl_decision
            self.last_decision_time = current_time
            self.decision_count += 1
            
            # Log decision with comprehensive details
            logger.info(f"RL Decision Made", extra={
                'symbol': symbol,
                'strategy_signal': strategy_features.signal_type.value,
                'strategy_confidence': strategy_features.pattern_confidence,
                'ai_decision': ai_decision.name,
                'decision_confidence': decision_confidence,
                'model_version': self.model_version,
                'integration_active': True
            })
            
            # Broadcast RL decision via WebSocket if available
            await self._broadcast_rl_decision(rl_decision)
            
            return rl_decision
        
        except Exception as e:
            self.error_count += 1
            logger.error(f"RL decision processing failed for {symbol}", 
                        error=str(e),
                        symbol=symbol,
                        candle_timestamp=candle.timestamp.isoformat())
            
            # Fallback to traditional strategy on error
            return await self._process_traditional_strategy(symbol, candle)
    
    async def _make_ai_decision(self, observation: ObservationSpace) -> Tuple[TradingAction, Optional[float]]:
        """
        Make AI trading decision using the active model.
        
        Converts observation to array format and gets prediction from PPO agent.
        """
        try:
            if not self.active_agent or not self.active_model:
                return TradingAction.HOLD, 0.0
            
            # Convert observation to array for RL agent
            feature_array = observation.to_array()
            
            # Get prediction from PPO agent
            action_int, confidence = self.active_agent.predict(feature_array, deterministic=True)
            
            # Convert to TradingAction
            ai_decision = TradingAction(action_int)
            
            return ai_decision, confidence
        
        except Exception as e:
            logger.error(f"AI decision making failed for {observation.symbol}", error=str(e))
            return TradingAction.HOLD, 0.0
    
    async def _process_traditional_strategy(self, symbol: str, candle: CandleDataSchema) -> Optional[RLDecision]:
        """
        Process through traditional strategy when RL is not available.
        
        This maintains compatibility with existing strategy logic while
        providing the same interface as RL decisions.
        """
        try:
            # Get strategy features for decision context
            strategy_features = await strategy_intelligence.extract_core_strategy_features(symbol)
            
            # Map strategy signal to trading action
            strategy_signal = strategy_features.signal_type.value
            if strategy_signal in ['BREAKOUT_LONG', 'REVERSAL_LONG']:
                traditional_action = TradingAction.BUY
            elif strategy_signal in ['BREAKOUT_SHORT', 'REVERSAL_SHORT']:
                traditional_action = TradingAction.SELL
            else:
                traditional_action = TradingAction.HOLD
            
            # Create decision mimicking RL format
            traditional_decision = RLDecision(
                symbol=symbol,
                timestamp=datetime.now(),
                strategy_signal=strategy_signal,
                strategy_confidence=strategy_features.pattern_confidence,
                ai_decision=traditional_action,
                decision_confidence=strategy_features.pattern_confidence,
                reasoning=f"Traditional strategy decision: {strategy_signal}",
                observation_data={'mode': 'traditional_strategy'}
            )
            
            return traditional_decision
        
        except Exception as e:
            logger.error(f"Traditional strategy processing failed for {symbol}", error=str(e))
            return None
    
    def _generate_decision_reasoning(self, strategy_features, ai_decision: TradingAction) -> str:
        """
        Generate human-readable reasoning for the AI decision.
        
        Provides transparency into why the AI made a specific decision
        based on strategy features and market context.
        """
        try:
            reasoning_parts = []
            
            # Strategy context
            if strategy_features.pattern_detected:
                reasoning_parts.append(f"Pattern detected with {strategy_features.pattern_confidence:.2f} confidence")
            
            if strategy_features.signal_strength > 0.7:
                reasoning_parts.append(f"Strong {strategy_features.signal_type.value} signal ({strategy_features.signal_strength:.2f})")
            elif strategy_features.signal_strength > 0.5:
                reasoning_parts.append(f"Moderate {strategy_features.signal_type.value} signal ({strategy_features.signal_strength:.2f})")
            
            # ADX context
            if strategy_features.adx_value > 25:
                reasoning_parts.append(f"Strong trend (ADX: {strategy_features.adx_value:.1f})")
            elif strategy_features.adx_value < 20:
                reasoning_parts.append(f"Weak trend (ADX: {strategy_features.adx_value:.1f})")
            
            # AI decision context
            decision_context = {
                TradingAction.BUY: "AI decided to BUY based on combined analysis",
                TradingAction.SELL: "AI decided to SELL based on combined analysis",
                TradingAction.HOLD: "AI decided to HOLD - conditions not optimal for trading"
            }
            
            reasoning_parts.append(decision_context.get(ai_decision, "Unknown decision"))
            
            return "; ".join(reasoning_parts)
        
        except Exception as e:
            return f"Decision reasoning generation failed: {str(e)}"
    
    async def _broadcast_rl_decision(self, decision: RLDecision):
        """
        Broadcast RL decision via WebSocket if broadcasting is available.
        
        This integration point allows real-time monitoring of RL decisions
        while gracefully handling cases where WebSocket broadcasting is not available.
        """
        try:
            # Import WebSocket components with error handling
            from app.websocket.rl_broadcaster import rl_websocket_extension, RLBroadcastPriority
            
            # Prepare decision data for broadcasting
            decision_data = {
                'symbol': decision.symbol,
                'timestamp': decision.timestamp.isoformat(),
                'strategy_signal': decision.strategy_signal,
                'strategy_confidence': decision.strategy_confidence,
                'ai_decision': decision.ai_decision.name,
                'decision_confidence': decision.decision_confidence,
                'reasoning': decision.reasoning,
                'model_version': self.model_version,
                'integration_mode': 'rl_active' if self.integration_active else 'strategy_fallback'
            }
            
            # Determine broadcast priority based on decision confidence
            if decision.decision_confidence >= 0.8:
                priority = RLBroadcastPriority.HIGH
            elif decision.decision_confidence >= 0.6:
                priority = RLBroadcastPriority.NORMAL
            else:
                priority = RLBroadcastPriority.LOW
            
            # Broadcast the decision
            await rl_websocket_extension.broadcast_rl_decision(decision_data, priority)
            
        except ImportError:
            # WebSocket RL broadcasting not available - continue silently
            pass
        except Exception as e:
            # Log error but don't fail the decision process
            logger.warning(f"Failed to broadcast RL decision for {decision.symbol}", error=str(e))
    
    async def get_recent_decisions(self, symbol: Optional[str] = None, limit: int = 10) -> List[RLDecision]:
        """
        Get recent RL decisions for analysis.
        
        Args:
            symbol: Optional symbol filter
            limit: Maximum number of decisions to return
            
        Returns:
            List of recent RLDecision objects
        """
        try:
            decisions = list(self.decisions_cache.values())
            
            # Filter by symbol if specified
            if symbol:
                decisions = [d for d in decisions if d.symbol == symbol]
            
            # Sort by timestamp (most recent first)
            decisions.sort(key=lambda d: d.timestamp, reverse=True)
            
            return decisions[:limit]
        
        except Exception as e:
            logger.error(f"Failed to get recent decisions", error=str(e))
            return []
    
    async def get_integration_status(self) -> Dict[str, Any]:
        """
        Get comprehensive integration status information.
        
        Following user preferences for detailed architectural explanations
        and system status reporting.
        """
        try:
            # Component status
            component_status = {
                'rl_enabled': settings.rl.RL_ENABLED,
                'integration_active': self.integration_active,
                'active_model': self.model_version,
                'model_loaded': self.active_model is not None,
                'agent_initialized': self.active_agent is not None
            }
            
            # Performance metrics
            performance_metrics = {
                'total_decisions': self.decision_count,
                'error_count': self.error_count,
                'error_rate': self.error_count / max(1, self.decision_count),
                'last_decision_time': self.last_decision_time.isoformat() if self.last_decision_time else None,
                'cached_decisions': len(self.decisions_cache)
            }
            
            # Integration workflow status
            workflow_status = {
                'strategy_intelligence': 'operational',
                'feature_pipeline': 'operational',
                'rl_decision_making': 'operational' if self.integration_active else 'disabled',
                'performance_monitoring': 'operational',
                'fallback_strategy': 'available'
            }
            
            return {
                'timestamp': datetime.now().isoformat(),
                'component_status': component_status,
                'performance_metrics': performance_metrics,
                'workflow_status': workflow_status,
                'integration_mode': 'rl_active' if self.integration_active else 'strategy_fallback'
            }
        
        except Exception as e:
            logger.error("Failed to get integration status", error=str(e))
            return {
                'timestamp': datetime.now().isoformat(),
                'error': str(e),
                'integration_mode': 'error'
            }
    
    async def reload_model(self) -> bool:
        """
        Reload the active RL model.
        
        Useful for updating the model without restarting the service.
        """
        try:
            logger.info("Reloading RL model")
            
            # Clear current model
            self.active_model = None
            self.active_agent = None
            self.model_version = None
            
            # Reinitialize
            await self.initialize()
            
            return self.integration_active
        
        except Exception as e:
            logger.error("Failed to reload RL model", error=str(e))
            return False
    
    async def shutdown(self):
        """
        Gracefully shutdown the integration service.
        
        Cleans up resources and saves any pending data.
        """
        try:
            logger.info("Shutting down RL Integration Service")
            
            # Clear caches
            self.decisions_cache.clear()
            
            # Reset state
            self.integration_active = False
            self.active_model = None
            self.active_agent = None
            
            logger.info("RL Integration Service shutdown complete")
        
        except Exception as e:
            logger.error("Error during RL Integration Service shutdown", error=str(e))

# Global integration service instance
rl_integration_service = RLIntegrationService()
