"""
Strategy Learner for Adaptive Trading Strategy Optimization

This module implements a learning loop that analyzes RL agent performance
and adapts the trading strategy based on successes and failures.
"""

import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from collections import defaultdict

import numpy as np

from app.core.logging import get_logger
from app.core.config import settings
from app.services.pattern_detection import pattern_manager
from app.services.signal_generator import signal_generator
from app.database.operations import db_service
from app.models.schemas import TradingSignalSchema, SignalType

from .base_types import TradingAction
from .strategy_intelligence import strategy_intelligence

logger = get_logger(__name__)


@dataclass
class StrategyPerformance:
    """Performance metrics for strategy components"""
    symbol: str
    pattern_success_rate: float
    signal_accuracy: float
    average_profit_per_trade: float
    win_loss_ratio: float
    total_trades: int
    timestamp: datetime


@dataclass
class StrategyAdjustment:
    """Adjustment parameters for strategy optimization"""
    symbol: str
    consolidation_threshold_multiplier: float  # Adjust pattern detection sensitivity
    adx_min_threshold: float  # Adjust ADX requirements
    risk_reward_ratio: float  # Adjust risk-reward targets
    confidence_threshold: float  # Adjust signal confidence requirements
    timestamp: datetime


class StrategyLearner:
    """Learns from trading performance and adapts strategy parameters"""
    
    def __init__(self):
        self.performance_history: Dict[str, List[StrategyPerformance]] = defaultdict(list)
        self.adjustments: Dict[str, List[StrategyAdjustment]] = defaultdict(list)
        self.initial_parameters: Dict[str, Dict[str, float]] = {}
        
    async def initialize_strategy_parameters(self, symbols: List[str]):
        """Initialize strategy parameters for learning"""
        for symbol in symbols:
            # Store initial parameters
            self.initial_parameters[symbol] = {
                'consolidation_threshold': settings.trading.CONSOLIDATION_BODY_SIZE_THRESHOLD,
                'adx_min': settings.trading.ADX_BREAKOUT_MIN,
                'risk_reward': settings.trading.RISK_REWARD_RATIO,
                'confidence_threshold': 0.7
            }
            
            logger.info(f"Initialized strategy parameters for {symbol}")
    
    async def analyze_rl_performance(self, 
                                   symbol: str, 
                                   episode_results: List[Dict[str, Any]]) -> StrategyPerformance:
        """Analyze RL agent performance for a symbol"""
        try:
            if not episode_results:
                return StrategyPerformance(
                    symbol=symbol,
                    pattern_success_rate=0.0,
                    signal_accuracy=0.0,
                    average_profit_per_trade=0.0,
                    win_loss_ratio=0.0,
                    total_trades=0,
                    timestamp=datetime.now()
                )
            
            # Calculate performance metrics
            total_episodes = len(episode_results)
            total_trades = sum(r.get('total_trades', 0) for r in episode_results)
            winning_episodes = sum(1 for r in episode_results if r.get('profit_loss', 0) > 0)
            total_pnl = sum(r.get('profit_loss', 0) for r in episode_results)
            
            # Pattern success rate (based on winning episodes)
            pattern_success_rate = winning_episodes / total_episodes if total_episodes > 0 else 0.0
            
            # Signal accuracy (based on winning trades)
            winning_trades = sum(r.get('winning_trades', 0) for r in episode_results)
            signal_accuracy = winning_trades / total_trades if total_trades > 0 else 0.0
            
            # Average profit per trade
            average_profit = total_pnl / total_trades if total_trades > 0 else 0.0
            
            # Win/loss ratio
            winning_trades_count = sum(r.get('winning_trades', 0) for r in episode_results)
            losing_trades_count = total_trades - winning_trades_count
            win_loss_ratio = winning_trades_count / losing_trades_count if losing_trades_count > 0 else float('inf')
            
            performance = StrategyPerformance(
                symbol=symbol,
                pattern_success_rate=pattern_success_rate,
                signal_accuracy=signal_accuracy,
                average_profit_per_trade=average_profit,
                win_loss_ratio=win_loss_ratio,
                total_trades=total_trades,
                timestamp=datetime.now()
            )
            
            # Store performance history
            self.performance_history[symbol].append(performance)
            
            logger.info(f"Performance analysis for {symbol}: "
                       f"Success Rate: {pattern_success_rate:.2f}, "
                       f"Accuracy: {signal_accuracy:.2f}, "
                       f"Avg Profit: {average_profit:+.2f}")
            
            return performance
            
        except Exception as e:
            logger.error(f"Performance analysis failed for {symbol}", error=str(e))
            return StrategyPerformance(
                symbol=symbol,
                pattern_success_rate=0.0,
                signal_accuracy=0.0,
                average_profit_per_trade=0.0,
                win_loss_ratio=0.0,
                total_trades=0,
                timestamp=datetime.now()
            )
    
    async def generate_strategy_adjustments(self, 
                                          symbol: str, 
                                          performance: StrategyPerformance) -> StrategyAdjustment:
        """Generate strategy adjustments based on performance analysis"""
        try:
            # Get current parameters
            current_params = self.initial_parameters.get(symbol, {})
            
            # Calculate adjustment factors based on performance
            consolidation_multiplier = 1.0
            adx_min_threshold = current_params.get('adx_min', 22.0)
            risk_reward_ratio = current_params.get('risk_reward', 2.0)
            confidence_threshold = current_params.get('confidence_threshold', 0.7)
            
            # Adjust consolidation threshold based on success rate
            if performance.pattern_success_rate < 0.4:  # Low success rate
                consolidation_multiplier = 1.2  # Make pattern detection less strict
                logger.info(f"Loosening consolidation criteria for {symbol}")
            elif performance.pattern_success_rate > 0.7:  # High success rate
                consolidation_multiplier = 0.8  # Make pattern detection more strict
                logger.info(f"Tightening consolidation criteria for {symbol}")
            
            # Adjust ADX requirements based on signal accuracy
            if performance.signal_accuracy < 0.5:  # Low accuracy
                adx_min_threshold = max(18.0, adx_min_threshold - 2.0)  # Lower ADX requirement
                logger.info(f"Lowering ADX threshold for {symbol}")
            elif performance.signal_accuracy > 0.7:  # High accuracy
                adx_min_threshold = min(26.0, adx_min_threshold + 1.0)  # Increase ADX requirement
                logger.info(f"Increasing ADX threshold for {symbol}")
            
            # Adjust risk-reward based on profitability
            if performance.average_profit_per_trade < 0:  # Losing money
                risk_reward_ratio = min(3.0, risk_reward_ratio + 0.5)  # Increase risk-reward
                logger.info(f"Increasing risk-reward ratio for {symbol}")
            elif performance.average_profit_per_trade > 50:  # Good profits
                risk_reward_ratio = max(1.5, risk_reward_ratio - 0.2)  # Decrease risk-reward
                logger.info(f"Decreasing risk-reward ratio for {symbol}")
            
            # Adjust confidence threshold based on win/loss ratio
            if performance.win_loss_ratio < 1.0:  # More losses than wins
                confidence_threshold = max(0.5, confidence_threshold - 0.1)  # Lower confidence requirement
                logger.info(f"Lowering confidence threshold for {symbol}")
            elif performance.win_loss_ratio > 2.0:  # Good win/loss ratio
                confidence_threshold = min(0.9, confidence_threshold + 0.05)  # Increase confidence requirement
                logger.info(f"Increasing confidence threshold for {symbol}")
            
            adjustment = StrategyAdjustment(
                symbol=symbol,
                consolidation_threshold_multiplier=consolidation_multiplier,
                adx_min_threshold=adx_min_threshold,
                risk_reward_ratio=risk_reward_ratio,
                confidence_threshold=confidence_threshold,
                timestamp=datetime.now()
            )
            
            # Store adjustment
            self.adjustments[symbol].append(adjustment)
            
            logger.info(f"Generated strategy adjustments for {symbol}: "
                       f"Consolidation: {consolidation_multiplier:.2f}x, "
                       f"ADX: {adx_min_threshold:.1f}, "
                       f"RR: {risk_reward_ratio:.1f}, "
                       f"Confidence: {confidence_threshold:.2f}")
            
            return adjustment
            
        except Exception as e:
            logger.error(f"Strategy adjustment generation failed for {symbol}", error=str(e))
            # Return default adjustment
            return StrategyAdjustment(
                symbol=symbol,
                consolidation_threshold_multiplier=1.0,
                adx_min_threshold=22.0,
                risk_reward_ratio=2.0,
                confidence_threshold=0.7,
                timestamp=datetime.now()
            )
    
    async def apply_strategy_adjustments(self, symbol: str, adjustment: StrategyAdjustment):
        """Apply strategy adjustments to the trading system"""
        try:
            # Update pattern detection parameters
            if hasattr(settings.trading, 'CONSOLIDATION_BODY_SIZE_THRESHOLD'):
                original_threshold = settings.trading.CONSOLIDATION_BODY_SIZE_THRESHOLD
                new_threshold = original_threshold * adjustment.consolidation_threshold_multiplier
                settings.trading.CONSOLIDATION_BODY_SIZE_THRESHOLD = new_threshold
                logger.info(f"Updated consolidation threshold for {symbol}: "
                           f"{original_threshold:.4f} -> {new_threshold:.4f}")
            
            # Update ADX parameters in signal generator
            if hasattr(settings.trading, 'ADX_BREAKOUT_MIN'):
                original_adx = settings.trading.ADX_BREAKOUT_MIN
                settings.trading.ADX_BREAKOUT_MIN = adjustment.adx_min_threshold
                logger.info(f"Updated ADX threshold for {symbol}: "
                           f"{original_adx:.1f} -> {adjustment.adx_min_threshold:.1f}")
            
            # Update risk-reward ratio
            if hasattr(settings.trading, 'RISK_REWARD_RATIO'):
                original_rr = settings.trading.RISK_REWARD_RATIO
                settings.trading.RISK_REWARD_RATIO = adjustment.risk_reward_ratio
                logger.info(f"Updated risk-reward ratio for {symbol}: "
                           f"{original_rr:.1f} -> {adjustment.risk_reward_ratio:.1f}")
            
            # Update signal generator confidence threshold
            # This would require modifying the signal generator directly
            # For now, we'll log the adjustment
            logger.info(f"Recommended confidence threshold for {symbol}: {adjustment.confidence_threshold:.2f}")
            
            # Store adjustment in database for persistence
            await self._store_adjustment_in_db(symbol, adjustment)
            
        except Exception as e:
            logger.error(f"Failed to apply strategy adjustments for {symbol}", error=str(e))
    
    async def _store_adjustment_in_db(self, symbol: str, adjustment: StrategyAdjustment):
        """Store strategy adjustment in database"""
        try:
            adjustment_data = {
                "symbol": symbol,
                "timestamp": adjustment.timestamp,
                "consolidation_multiplier": adjustment.consolidation_threshold_multiplier,
                "adx_threshold": adjustment.adx_min_threshold,
                "risk_reward_ratio": adjustment.risk_reward_ratio,
                "confidence_threshold": adjustment.confidence_threshold,
                "metadata": {
                    "source": "rl_strategy_learner",
                    "version": "1.0"
                }
            }
            
            # In a real implementation, you would store this in the database
            # For now, we'll just log it
            logger.debug(f"Stored adjustment for {symbol}: {json.dumps(adjustment_data, default=str)}")
            
        except Exception as e:
            logger.error(f"Failed to store adjustment for {symbol}", error=str(e))
    
    async def get_performance_summary(self, symbol: str, days: int = 7) -> Dict[str, Any]:
        """Get performance summary for a symbol"""
        try:
            cutoff_time = datetime.now() - timedelta(days=days)
            
            # Filter recent performance data
            recent_performances = [
                p for p in self.performance_history.get(symbol, [])
                if p.timestamp >= cutoff_time
            ]
            
            if not recent_performances:
                return {"symbol": symbol, "message": "No recent performance data"}
            
            # Calculate summary statistics
            avg_success_rate = np.mean([p.pattern_success_rate for p in recent_performances])
            avg_accuracy = np.mean([p.signal_accuracy for p in recent_performances])
            avg_profit = np.mean([p.average_profit_per_trade for p in recent_performances])
            total_trades = sum([p.total_trades for p in recent_performances])
            
            return {
                "symbol": symbol,
                "period_days": days,
                "average_success_rate": avg_success_rate,
                "average_accuracy": avg_accuracy,
                "average_profit_per_trade": avg_profit,
                "total_trades": total_trades,
                "performance_records": len(recent_performances)
            }
            
        except Exception as e:
            logger.error(f"Performance summary failed for {symbol}", error=str(e))
            return {"symbol": symbol, "error": str(e)}
    
    async def run_learning_cycle(self, 
                               symbol: str, 
                               episode_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Run complete learning cycle: analyze -> adjust -> apply"""
        try:
            logger.info(f"Starting learning cycle for {symbol}")
            
            # Analyze performance
            performance = await self.analyze_rl_performance(symbol, episode_results)
            
            # Generate adjustments
            adjustment = await self.generate_strategy_adjustments(symbol, performance)
            
            # Apply adjustments
            await self.apply_strategy_adjustments(symbol, adjustment)
            
            # Get performance summary
            summary = await self.get_performance_summary(symbol)
            
            result = {
                "symbol": symbol,
                "performance": asdict(performance),
                "adjustment": asdict(adjustment),
                "summary": summary,
                "status": "completed"
            }
            
            logger.info(f"Learning cycle completed for {symbol}")
            return result
            
        except Exception as e:
            logger.error(f"Learning cycle failed for {symbol}", error=str(e))
            return {
                "symbol": symbol,
                "error": str(e),
                "status": "failed"
            }
    
    async def run_batch_learning_cycle(self, 
                                     results_by_symbol: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
        """Run learning cycle for multiple symbols"""
        results = {}
        
        for symbol, episode_results in results_by_symbol.items():
            result = await self.run_learning_cycle(symbol, episode_results)
            results[symbol] = result
        
        return results
    
    def get_learning_history(self, symbol: str = None) -> Dict[str, Any]:
        """Get learning history"""
        if symbol:
            return {
                "symbol": symbol,
                "performances": [asdict(p) for p in self.performance_history.get(symbol, [])],
                "adjustments": [asdict(a) for a in self.adjustments.get(symbol, [])]
            }
        
        # Return all history
        all_history = {}
        for sym in self.performance_history.keys():
            all_history[sym] = {
                "performances": [asdict(p) for p in self.performance_history.get(sym, [])],
                "adjustments": [asdict(a) for a in self.adjustments.get(sym, [])]
            }
        
        return all_history

# Global strategy learner instance
strategy_learner = StrategyLearner()