"""
Performance Monitor for RL Trading System

This module tracks AI trading performance, strategy signal utilization,
and decision quality metrics to ensure the RL system is operating
effectively and aligned with the underlying strategy intelligence.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from collections import defaultdict

from app.core.config import settings
from app.core.logging import get_logger
from app.database.operations import db_service

from .interfaces import IPerformanceMonitor
from .base_types import TradingAction

logger = get_logger(__name__)


@dataclass
class DecisionMetrics:
    """Metrics for AI trading decision tracking"""
    decision_id: str
    symbol: str
    timestamp: datetime
    strategy_signal: str
    strategy_confidence: float
    ai_decision: TradingAction
    decision_confidence: float
    outcome_pnl: Optional[float] = None
    trade_executed: bool = False
    alignment_score: float = 0.0


@dataclass
class PerformanceSnapshot:
    """Performance snapshot for a specific time period"""
    period_start: datetime
    period_end: datetime
    total_decisions: int
    strategy_alignment_rate: float
    signal_utilization_rate: float
    decision_accuracy: float
    avg_decision_confidence: float
    total_pnl: float
    sharpe_ratio: Optional[float] = None
    max_drawdown: float = 0.0


class PerformanceMonitor(IPerformanceMonitor):
    """
    Monitors and tracks RL trading performance with focus on:
    1. AI decision quality and accuracy
    2. Strategy signal alignment and utilization  
    3. Trading performance metrics
    4. Risk-adjusted returns and drawdown analysis
    
    Following user preferences for comprehensive log analysis including
    system status, error identification, component health checks, and
    clear resolution summaries.
    """
    
    def __init__(self):
        self.decision_cache: Dict[str, DecisionMetrics] = {}
        self.performance_cache: Dict[str, List[PerformanceSnapshot]] = {}
        
        # Tracking configuration
        self.max_cache_size = 10000
        self.performance_update_interval = settings.rl.PERFORMANCE_UPDATE_INTERVAL
        
        # Performance thresholds for health monitoring
        self.health_thresholds = {
            'min_strategy_alignment': 0.7,  # 70% minimum alignment with strategy
            'min_signal_utilization': 0.5,  # 50% minimum signal utilization
            'min_decision_accuracy': 0.6,   # 60% minimum decision accuracy
            'max_drawdown_threshold': 0.1   # 10% maximum drawdown
        }
        
        # Component health status
        self.component_health: Dict[str, Dict[str, Any]] = {
            'decision_tracking': {'status': 'healthy', 'last_update': datetime.now()},
            'strategy_alignment': {'status': 'healthy', 'last_update': datetime.now()},
            'performance_calculation': {'status': 'healthy', 'last_update': datetime.now()},
            'database_operations': {'status': 'healthy', 'last_update': datetime.now()}
        }
    
    async def track_decision(self, 
                           symbol: str,
                           timestamp: datetime,
                           strategy_signal: str,
                           ai_decision: TradingAction,
                           decision_confidence: float) -> None:
        """
        Track an AI trading decision with comprehensive logging.
        
        Following user preference for detailed log analysis including
        system status and component health checks.
        """
        try:
            decision_id = f"{symbol}_{timestamp.strftime('%Y%m%d_%H%M%S')}_{ai_decision.name}"
            
            # Create decision metrics
            decision_metrics = DecisionMetrics(
                decision_id=decision_id,
                symbol=symbol,
                timestamp=timestamp,
                strategy_signal=strategy_signal,
                strategy_confidence=0.0,  # Will be updated when available
                ai_decision=ai_decision,
                decision_confidence=decision_confidence,
                alignment_score=self._calculate_alignment_score(strategy_signal, ai_decision)
            )
            
            # Cache decision
            self.decision_cache[decision_id] = decision_metrics
            
            # Maintain cache size
            if len(self.decision_cache) > self.max_cache_size:
                oldest_key = min(self.decision_cache.keys(), 
                               key=lambda k: self.decision_cache[k].timestamp)
                del self.decision_cache[oldest_key]
            
            # Store in database
            await self._store_decision_in_database(decision_metrics)
            
            # Update component health
            self.component_health['decision_tracking'] = {
                'status': 'healthy',
                'last_update': datetime.now(),
                'last_decision_id': decision_id
            }
            
            # Log decision with comprehensive details
            logger.info(f"AI Decision Tracked", extra={
                'decision_id': decision_id,
                'symbol': symbol,
                'strategy_signal': strategy_signal,
                'ai_decision': ai_decision.name,
                'decision_confidence': decision_confidence,
                'alignment_score': decision_metrics.alignment_score,
                'component_status': 'healthy'
            })
        
        except Exception as e:
            # Update component health on error
            self.component_health['decision_tracking'] = {
                'status': 'error',
                'last_update': datetime.now(),
                'error_message': str(e)
            }
            
            logger.error(f"Failed to track AI decision for {symbol}", 
                        error=str(e),
                        symbol=symbol,
                        timestamp=timestamp.isoformat(),
                        component='decision_tracking')
    
    async def track_outcome(self, decision_id: str, outcome_pnl: float) -> None:
        """
        Track the outcome of a trading decision with detailed logging.
        """
        try:
            # Update cached decision
            if decision_id in self.decision_cache:
                self.decision_cache[decision_id].outcome_pnl = outcome_pnl
                self.decision_cache[decision_id].trade_executed = True
            
            # Update database
            await db_service.execute_query("""
                UPDATE simple_rl_decisions 
                SET outcome_pnl = %s, trade_executed = TRUE 
                WHERE id = (
                    SELECT id FROM simple_rl_decisions 
                    WHERE symbol || '_' || to_char(timestamp, 'YYYYMMDD_HH24MISS') || '_' || ai_decision = %s
                    ORDER BY timestamp DESC LIMIT 1
                )
            """, (outcome_pnl, decision_id))
            
            logger.info(f"Decision outcome tracked: {decision_id} -> PnL: {outcome_pnl}")
        
        except Exception as e:
            logger.error(f"Failed to track outcome for decision {decision_id}", error=str(e))
    
    async def calculate_strategy_alignment(self, 
                                         model_version: str,
                                         period_days: int = 30) -> float:
        """
        Calculate how well AI decisions align with high-confidence strategy signals.
        
        Provides detailed analysis following user preference for comprehensive
        log analysis with clear resolution summaries.
        """
        try:
            start_date = datetime.now() - timedelta(days=period_days)
            
            # Get decisions from database
            decisions_data = await db_service.execute_query("""
                SELECT strategy_signal, strategy_confidence, ai_decision, decision_confidence
                FROM simple_rl_decisions 
                WHERE timestamp >= %s
                AND strategy_confidence > 0.7  -- High confidence signals only
            """, (start_date,))
            
            if not decisions_data:
                logger.warning(f"No high-confidence decisions found for alignment calculation")
                return 0.0
            
            aligned_decisions = 0
            total_decisions = len(decisions_data)
            
            for decision in decisions_data:
                alignment_score = self._calculate_alignment_score(
                    decision['strategy_signal'], 
                    TradingAction[decision['ai_decision']]
                )
                if alignment_score > 0.5:  # Threshold for alignment
                    aligned_decisions += 1
            
            alignment_rate = aligned_decisions / total_decisions
            
            # Update component health based on alignment
            alignment_status = 'healthy' if alignment_rate >= self.health_thresholds['min_strategy_alignment'] else 'warning'
            self.component_health['strategy_alignment'] = {
                'status': alignment_status,
                'last_update': datetime.now(),
                'alignment_rate': alignment_rate,
                'period_days': period_days
            }
            
            # Comprehensive logging
            logger.info(f"Strategy Alignment Analysis Complete", extra={
                'model_version': model_version,
                'period_days': period_days,
                'total_decisions': total_decisions,
                'aligned_decisions': aligned_decisions,
                'alignment_rate': alignment_rate,
                'component_status': alignment_status,
                'threshold': self.health_thresholds['min_strategy_alignment']
            })
            
            return alignment_rate
        
        except Exception as e:
            self.component_health['strategy_alignment'] = {
                'status': 'error',
                'last_update': datetime.now(),
                'error_message': str(e)
            }
            
            logger.error(f"Strategy alignment calculation failed", 
                        error=str(e),
                        model_version=model_version,
                        period_days=period_days)
            return 0.0
    
    async def calculate_signal_utilization(self, 
                                          model_version: str,
                                          period_days: int = 30) -> float:
        """
        Calculate percentage of strategy signals acted upon by AI.
        
        Includes detailed data flow pipeline verification as per user preferences.
        """
        try:
            start_date = datetime.now() - timedelta(days=period_days)
            
            # Get strategy signals from observations
            signals_data = await db_service.execute_query("""
                SELECT strategy_signal, COUNT(*) as signal_count
                FROM simple_rl_observations 
                WHERE timestamp >= %s
                AND strategy_signal IN ('BREAKOUT_LONG', 'BREAKOUT_SHORT', 'REVERSAL_LONG', 'REVERSAL_SHORT')
                GROUP BY strategy_signal
            """, (start_date,))
            
            # Get AI decisions
            decisions_data = await db_service.execute_query("""
                SELECT ai_decision, COUNT(*) as decision_count
                FROM simple_rl_decisions 
                WHERE timestamp >= %s
                AND ai_decision IN ('BUY', 'SELL')
                GROUP BY ai_decision
            """, (start_date,))
            
            total_signals = sum(row['signal_count'] for row in signals_data)
            total_actions = sum(row['decision_count'] for row in decisions_data)
            
            utilization_rate = total_actions / total_signals if total_signals > 0 else 0.0
            
            # Data flow pipeline verification
            pipeline_health = {
                'observations_collected': total_signals > 0,
                'decisions_generated': total_actions > 0,
                'utilization_rate_healthy': utilization_rate >= self.health_thresholds['min_signal_utilization']
            }
            
            # Update component health
            utilization_status = 'healthy' if utilization_rate >= self.health_thresholds['min_signal_utilization'] else 'warning'
            self.component_health['strategy_alignment']['utilization_metrics'] = {
                'utilization_rate': utilization_rate,
                'total_signals': total_signals,
                'total_actions': total_actions,
                'pipeline_health': pipeline_health
            }
            
            # Comprehensive logging with data flow verification
            logger.info(f"Signal Utilization Analysis Complete", extra={
                'model_version': model_version,
                'period_days': period_days,
                'total_signals': total_signals,
                'total_actions': total_actions,
                'utilization_rate': utilization_rate,
                'pipeline_health': pipeline_health,
                'component_status': utilization_status
            })
            
            return utilization_rate
        
        except Exception as e:
            logger.error(f"Signal utilization calculation failed", 
                        error=str(e),
                        model_version=model_version,
                        period_days=period_days)
            return 0.0
    
    async def get_performance_metrics(self, 
                                    model_version: str,
                                    symbol: Optional[str] = None) -> Dict[str, float]:
        """
        Get comprehensive performance metrics with detailed system status.
        
        Provides complete component health checks and clear resolution summaries
        following user preferences.
        """
        try:
            # Performance calculation component health check
            calculation_start = datetime.now()
            
            # Base query conditions
            conditions = ["1=1"]
            params = []
            
            if symbol:
                conditions.append("symbol = %s")
                params.append(symbol)
            
            # Get trading performance data
            performance_data = await db_service.execute_query(f"""
                SELECT 
                    COUNT(*) as total_trades,
                    COUNT(CASE WHEN outcome_pnl > 0 THEN 1 END) as winning_trades,
                    SUM(outcome_pnl) as total_pnl,
                    AVG(outcome_pnl) as avg_pnl,
                    STDDEV(outcome_pnl) as pnl_stddev,
                    AVG(decision_confidence) as avg_confidence
                FROM simple_rl_decisions 
                WHERE {' AND '.join(conditions)}
                AND trade_executed = TRUE
                AND outcome_pnl IS NOT NULL
            """, params)
            
            if not performance_data or performance_data[0]['total_trades'] == 0:
                return self._get_empty_metrics("No trading data available")
            
            data = performance_data[0]
            
            # Calculate metrics
            total_trades = data['total_trades'] or 0
            winning_trades = data['winning_trades'] or 0
            total_pnl = float(data['total_pnl'] or 0)
            avg_pnl = float(data['avg_pnl'] or 0)
            pnl_stddev = float(data['pnl_stddev'] or 0)
            avg_confidence = float(data['avg_confidence'] or 0)
            
            # Calculate derived metrics
            win_rate = winning_trades / total_trades if total_trades > 0 else 0.0
            sharpe_ratio = avg_pnl / pnl_stddev if pnl_stddev > 0 else 0.0
            
            # Calculate additional metrics
            strategy_alignment = await self.calculate_strategy_alignment(model_version)
            signal_utilization = await self.calculate_signal_utilization(model_version)
            
            # Component health assessment
            calculation_duration = (datetime.now() - calculation_start).total_seconds()
            performance_healthy = (
                win_rate >= 0.5 and 
                total_pnl > 0 and 
                strategy_alignment >= self.health_thresholds['min_strategy_alignment']
            )
            
            self.component_health['performance_calculation'] = {
                'status': 'healthy' if performance_healthy else 'warning',
                'last_update': datetime.now(),
                'calculation_duration_ms': calculation_duration * 1000,
                'data_quality': {
                    'total_trades': total_trades,
                    'data_completeness': 1.0 if total_trades > 0 else 0.0
                }
            }
            
            metrics = {
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'win_rate': win_rate,
                'total_pnl': total_pnl,
                'avg_pnl': avg_pnl,
                'sharpe_ratio': sharpe_ratio,
                'avg_decision_confidence': avg_confidence,
                'strategy_alignment': strategy_alignment,
                'signal_utilization': signal_utilization
            }
            
            # Comprehensive logging with system status
            logger.info(f"Performance Metrics Calculated", extra={
                'model_version': model_version,
                'symbol': symbol or 'ALL',
                'metrics': metrics,
                'calculation_duration_ms': calculation_duration * 1000,
                'component_health': {k: v['status'] for k, v in self.component_health.items()},
                'system_status': 'healthy' if performance_healthy else 'warning'
            })
            
            return metrics
        
        except Exception as e:
            # Error handling with component health update
            self.component_health['performance_calculation'] = {
                'status': 'error',
                'last_update': datetime.now(),
                'error_message': str(e)
            }
            
            logger.error(f"Performance metrics calculation failed", 
                        error=str(e),
                        model_version=model_version,
                        symbol=symbol,
                        component='performance_calculation')
            
            return self._get_empty_metrics(f"Calculation error: {str(e)}")
    
    async def get_system_health_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive system health report with component status,
        error identification, and clear resolution summaries.
        
        Following user preference for detailed log analysis.
        """
        try:
            health_report = {
                'overall_status': 'healthy',
                'timestamp': datetime.now().isoformat(),
                'components': {},
                'recommendations': [],
                'error_summary': [],
                'data_flow_status': {}
            }
            
            # Component health assessment
            for component, health_info in self.component_health.items():
                health_report['components'][component] = {
                    'status': health_info['status'],
                    'last_update': health_info['last_update'].isoformat(),
                    'details': {k: v for k, v in health_info.items() 
                              if k not in ['status', 'last_update']}
                }
                
                # Collect errors
                if health_info['status'] == 'error':
                    health_report['overall_status'] = 'error'
                    health_report['error_summary'].append({
                        'component': component,
                        'error': health_info.get('error_message', 'Unknown error'),
                        'timestamp': health_info['last_update'].isoformat()
                    })
                elif health_info['status'] == 'warning':
                    if health_report['overall_status'] == 'healthy':
                        health_report['overall_status'] = 'warning'
            
            # Data flow pipeline verification
            try:
                recent_observations = await db_service.execute_query("""
                    SELECT COUNT(*) as count FROM simple_rl_observations 
                    WHERE timestamp >= %s
                """, (datetime.now() - timedelta(hours=1),))
                
                recent_decisions = await db_service.execute_query("""
                    SELECT COUNT(*) as count FROM simple_rl_decisions 
                    WHERE timestamp >= %s
                """, (datetime.now() - timedelta(hours=1),))
                
                health_report['data_flow_status'] = {
                    'observations_last_hour': recent_observations[0]['count'] if recent_observations else 0,
                    'decisions_last_hour': recent_decisions[0]['count'] if recent_decisions else 0,
                    'pipeline_active': (recent_observations[0]['count'] if recent_observations else 0) > 0
                }
            
            except Exception as e:
                health_report['data_flow_status'] = {'error': str(e)}
            
            # Generate recommendations
            if health_report['overall_status'] == 'error':
                health_report['recommendations'].append(
                    "CRITICAL: Address component errors immediately - system functionality compromised"
                )
            elif health_report['overall_status'] == 'warning':
                health_report['recommendations'].append(
                    "ATTENTION: Monitor warning components - performance may be degraded"
                )
            else:
                health_report['recommendations'].append(
                    "SUCCESS: All components healthy - system operating normally"
                )
            
            # Add specific component recommendations
            for error in health_report['error_summary']:
                health_report['recommendations'].append(
                    f"FIX: {error['component']} - {error['error']}"
                )
            
            logger.info(f"System Health Report Generated", extra={
                'overall_status': health_report['overall_status'],
                'component_count': len(health_report['components']),
                'error_count': len(health_report['error_summary']),
                'data_flow_active': health_report['data_flow_status'].get('pipeline_active', False)
            })
            
            return health_report
        
        except Exception as e:
            logger.error(f"Failed to generate system health report", error=str(e))
            return {
                'overall_status': 'error',
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
    
    def _calculate_alignment_score(self, strategy_signal: str, ai_decision: TradingAction) -> float:
        """Calculate alignment score between strategy signal and AI decision"""
        try:
            # Define alignment mappings
            alignments = {
                ('BREAKOUT_LONG', TradingAction.BUY): 1.0,
                ('BREAKOUT_SHORT', TradingAction.SELL): 1.0,
                ('REVERSAL_LONG', TradingAction.BUY): 1.0,
                ('REVERSAL_SHORT', TradingAction.SELL): 1.0,
                ('HOLD', TradingAction.HOLD): 1.0,
            }
            
            return alignments.get((strategy_signal, ai_decision), 0.0)
        
        except Exception:
            return 0.0
    
    async def _store_decision_in_database(self, decision_metrics: DecisionMetrics):
        """Store decision metrics in database"""
        try:
            await db_service.execute_query("""
                INSERT INTO simple_rl_decisions 
                (symbol, timestamp, strategy_signal, strategy_confidence, ai_decision, 
                 decision_confidence, outcome_pnl, trade_executed)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                decision_metrics.symbol,
                decision_metrics.timestamp,
                decision_metrics.strategy_signal,
                decision_metrics.strategy_confidence,
                decision_metrics.ai_decision.name,
                decision_metrics.decision_confidence,
                decision_metrics.outcome_pnl,
                decision_metrics.trade_executed
            ))
            
            # Update database operations health
            self.component_health['database_operations'] = {
                'status': 'healthy',
                'last_update': datetime.now(),
                'last_operation': 'decision_insert'
            }
        
        except Exception as e:
            self.component_health['database_operations'] = {
                'status': 'error',
                'last_update': datetime.now(),
                'error_message': str(e),
                'last_operation': 'decision_insert'
            }
            raise
    
    def _get_empty_metrics(self, reason: str) -> Dict[str, float]:
        """Return empty metrics with reason"""
        return {
            'total_trades': 0,
            'winning_trades': 0,
            'win_rate': 0.0,
            'total_pnl': 0.0,
            'avg_pnl': 0.0,
            'sharpe_ratio': 0.0,
            'avg_decision_confidence': 0.0,
            'strategy_alignment': 0.0,
            'signal_utilization': 0.0,
            'reason': reason
        }


# Global instance
performance_monitor = PerformanceMonitor()