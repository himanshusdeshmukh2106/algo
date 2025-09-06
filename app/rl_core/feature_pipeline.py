"""
Feature Engineering Pipeline

This module implements the feature engineering pipeline that combines
strategy intelligence with essential market data to create the optimal
observation space for RL decision making.
"""

import asyncio
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from sklearn.preprocessing import StandardScaler, MinMaxScaler
import joblib

from app.core.logging import get_logger
from app.database.operations import db_service

from .interfaces import IFeaturePipeline
from .base_types import (
    ObservationSpace, 
    StrategyFeatures, 
    MarketFeatures, 
    PortfolioState,
    SignalType
)
from .strategy_intelligence import strategy_intelligence
from .market_processors import rsi_processor, volume_processor

logger = get_logger(__name__)


@dataclass
class FeatureValidationResult:
    """Result of feature validation"""
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    feature_completeness: float  # 0-1 scale


@dataclass
class FeatureMetrics:
    """Metrics about feature quality and distribution"""
    feature_names: List[str]
    feature_means: List[float]
    feature_stds: List[float]
    missing_values: Dict[str, int]
    outliers: Dict[str, int]
    correlation_matrix: Optional[np.ndarray] = None


class FeaturePipeline(IFeaturePipeline):
    """
    Feature engineering pipeline for RL trading environment.
    
    Combines strategy intelligence with essential market data while
    maintaining simplicity to avoid feature noise and overfitting.
    """
    
    def __init__(self):
        # Feature normalization
        self.scaler: Optional[StandardScaler] = None
        self.scaler_fitted = False
        
        # Feature validation thresholds
        self.validation_config = {
            'rsi_range': (0, 100),
            'volume_ratio_max': 10.0,  # Cap extreme volume ratios
            'price_change_max': 0.2,   # 20% max price change per step
            'adx_max': 100.0,
            'confidence_range': (0, 1)
        }
        
        # Feature cache for performance
        self.feature_cache: Dict[str, Tuple[ObservationSpace, datetime]] = {}
        self.cache_ttl_seconds = 30  # Cache features for 30 seconds
        
        # Feature tracking for analysis
        self.feature_history: List[ObservationSpace] = []
        self.max_history_size = 1000
    
    async def extract_features(self, symbol: str, timestamp: datetime = None) -> ObservationSpace:
        """
        Extract complete feature set for RL agent observation.
        
        This is the main interface for getting features. It combines:
        1. Strategy intelligence from existing pattern detection
        2. Essential market context (RSI + Volume)
        3. Current portfolio state
        
        Args:
            symbol: Stock symbol to analyze
            timestamp: Current timestamp (defaults to now)
            
        Returns:
            ObservationSpace with all required features
        """
        try:
            timestamp = timestamp or datetime.now()
            
            # Check cache first
            cached_observation = self._get_cached_features(symbol)
            if cached_observation:
                return cached_observation
            
            # Extract strategy intelligence features
            strategy_features = await strategy_intelligence.extract_core_strategy_features(symbol)
            
            # Extract essential market context
            market_features = await self._extract_market_features(symbol)
            
            # Get current portfolio state  
            portfolio_state = await self._extract_portfolio_features(symbol)
            
            # Create complete observation space
            observation = ObservationSpace(
                strategy_features=strategy_features,
                market_features=market_features,
                portfolio_state=portfolio_state,
                timestamp=timestamp,
                symbol=symbol
            )
            
            # Cache the observation
            self._cache_features(symbol, observation)
            
            # Track feature history for analysis
            self._track_feature_history(observation)
            
            # Store features in database for analysis
            await self._store_features_async(observation)
            
            return observation
        
        except Exception as e:
            logger.error(f"Feature extraction failed for {symbol}", error=str(e))
            # Return safe default features on error
            return await self._get_default_observation(symbol, timestamp or datetime.now())
    
    async def validate_features(self, observation: ObservationSpace) -> bool:
        """
        Validate feature completeness and quality.
        
        Ensures features are within expected ranges and complete.
        Critical for stable RL training.
        """
        try:
            validation_result = await self._detailed_feature_validation(observation)
            return validation_result.is_valid and validation_result.feature_completeness > 0.8
        
        except Exception as e:
            logger.error(f"Feature validation failed for {observation.symbol}", error=str(e))
            return False
    
    def normalize_features(self, observation: ObservationSpace) -> ObservationSpace:
        """
        Normalize features for neural network input.
        
        The base ObservationSpace.to_array() already includes normalization,
        but this method allows for additional preprocessing if needed.
        """
        try:
            # Get feature array
            feature_array = observation.to_array()
            
            # Apply additional normalization if scaler is fitted
            if self.scaler_fitted and self.scaler is not None:
                # Note: In practice, the built-in normalization in to_array() is sufficient
                # This is here for potential future enhancements
                pass
            
            return observation  # Return original observation as normalization is built-in
        
        except Exception as e:
            logger.error(f"Feature normalization failed for {observation.symbol}", error=str(e))
            return observation
    
    async def _extract_market_features(self, symbol: str) -> MarketFeatures:
        """Extract essential market context features"""
        try:
            # Get RSI for momentum confirmation
            current_rsi = await rsi_processor.get_current_rsi(symbol)
            
            # Get volume ratio for confirmation signals
            volume_ratio = await volume_processor.get_volume_ratio(symbol)
            
            # Get current price
            current_price = await self._get_current_price(symbol)
            
            return MarketFeatures(
                rsi_value=current_rsi,
                volume_ratio=min(volume_ratio, self.validation_config['volume_ratio_max']),  # Cap extreme values
                current_price=current_price
            )
        
        except Exception as e:
            logger.error(f"Market feature extraction failed for {symbol}", error=str(e))
            # Return neutral market features on error
            return MarketFeatures(
                rsi_value=50.0,  # Neutral RSI
                volume_ratio=1.0,  # Normal volume
                current_price=100.0  # Default price
            )
    
    async def _extract_portfolio_features(self, symbol: str) -> PortfolioState:
        """Extract current portfolio state features"""
        try:
            # In a real implementation, this would get actual portfolio state
            # For now, return default state
            return PortfolioState(
                position_size=0.0,
                unrealized_pnl=0.0,
                available_capital=100000.0
            )
        
        except Exception as e:
            logger.error(f"Portfolio feature extraction failed for {symbol}", error=str(e))
            return PortfolioState(
                position_size=0.0,
                unrealized_pnl=0.0,
                available_capital=100000.0
            )
    
    async def _get_current_price(self, symbol: str) -> float:
        """Get current market price for the symbol"""
        try:
            # Use existing data manager to get latest price
            from app.services.data_manager import data_manager
            recent_candles = await data_manager.get_recent_candles(symbol, 1)
            
            if recent_candles:
                return recent_candles[0].close
            else:
                logger.warning(f"No recent candles available for {symbol}")
                return 100.0  # Default price
        
        except Exception as e:
            logger.error(f"Failed to get current price for {symbol}", error=str(e))
            return 100.0
    
    def _get_cached_features(self, symbol: str) -> Optional[ObservationSpace]:
        """Get cached features if still valid"""
        if symbol in self.feature_cache:
            cached_observation, cache_time = self.feature_cache[symbol]
            
            # Check if cache is still valid
            if (datetime.now() - cache_time).total_seconds() < self.cache_ttl_seconds:
                return cached_observation
            else:
                # Remove expired cache
                del self.feature_cache[symbol]
        
        return None
    
    def _cache_features(self, symbol: str, observation: ObservationSpace):
        """Cache features for performance"""
        self.feature_cache[symbol] = (observation, datetime.now())
        
        # Clean old cache entries to prevent memory leak
        if len(self.feature_cache) > 100:  # Limit cache size
            oldest_symbol = min(self.feature_cache.keys(), 
                              key=lambda s: self.feature_cache[s][1])
            del self.feature_cache[oldest_symbol]
    
    def _track_feature_history(self, observation: ObservationSpace):
        """Track feature history for analysis and debugging"""
        self.feature_history.append(observation)
        
        # Limit history size
        if len(self.feature_history) > self.max_history_size:
            self.feature_history.pop(0)
    
    async def _store_features_async(self, observation: ObservationSpace):
        """Store features in database for analysis"""
        try:
            # Store in simple_rl_observations table
            feature_data = {
                'symbol': observation.symbol,
                'timestamp': observation.timestamp,
                'strategy_signal': observation.strategy_features.signal_type.value,
                'strategy_confidence': observation.strategy_features.pattern_confidence,
                'pattern_detected': observation.strategy_features.pattern_detected,
                'adx_value': observation.strategy_features.adx_value,
                'rsi_value': observation.market_features.rsi_value,
                'volume_ratio': observation.market_features.volume_ratio,
                'current_price': observation.market_features.current_price,
                'position_size': observation.portfolio_state.position_size,
                'unrealized_pnl': observation.portfolio_state.unrealized_pnl
            }
            
            # Insert into database (non-blocking)
            asyncio.create_task(self._insert_observation_data(feature_data))
        
        except Exception as e:
            logger.debug(f"Feature storage failed for {observation.symbol}: {e}")
            # Non-critical error, continue without storing
    
    async def _insert_observation_data(self, feature_data: Dict[str, Any]):
        """Insert observation data into database"""
        try:
            await db_service.insert_simple_rl_observation(feature_data)
        except Exception as e:
            logger.debug(f"Database insert failed: {e}")
            # Non-critical, continue without error
    
    async def _detailed_feature_validation(self, observation: ObservationSpace) -> FeatureValidationResult:
        """Perform detailed feature validation with error reporting"""
        errors = []
        warnings = []
        valid_features = 0
        total_features = 11  # Total number of features in our simplified space
        
        try:
            # Validate strategy features
            sf = observation.strategy_features
            
            if not isinstance(sf.pattern_detected, bool):
                errors.append("pattern_detected must be boolean")
            else:
                valid_features += 1
            
            if not (0 <= sf.pattern_confidence <= 1):
                errors.append(f"pattern_confidence out of range: {sf.pattern_confidence}")
            else:
                valid_features += 1
            
            if not isinstance(sf.signal_type, SignalType):
                errors.append("signal_type must be SignalType enum")
            else:
                valid_features += 1
            
            if not (0 <= sf.signal_strength <= 1):
                errors.append(f"signal_strength out of range: {sf.signal_strength}")
            else:
                valid_features += 1
            
            if not (0 <= sf.adx_value <= 100):
                errors.append(f"adx_value out of range: {sf.adx_value}")
            else:
                valid_features += 1
            
            # Validate market features
            mf = observation.market_features
            
            if not (0 <= mf.rsi_value <= 100):
                errors.append(f"rsi_value out of range: {mf.rsi_value}")
            else:
                valid_features += 1
            
            if mf.volume_ratio <= 0:
                errors.append(f"volume_ratio must be positive: {mf.volume_ratio}")
            elif mf.volume_ratio > self.validation_config['volume_ratio_max']:
                warnings.append(f"High volume ratio: {mf.volume_ratio}")
                valid_features += 1
            else:
                valid_features += 1
            
            if mf.current_price <= 0:
                errors.append(f"current_price must be positive: {mf.current_price}")
            else:
                valid_features += 1
            
            # Validate portfolio features
            pf = observation.portfolio_state
            
            # Position size can be negative (short positions)
            valid_features += 1  # Always valid
            
            # PnL can be negative
            valid_features += 1  # Always valid
            
            if pf.available_capital < 0:
                errors.append(f"available_capital cannot be negative: {pf.available_capital}")
            else:
                valid_features += 1
            
            # Calculate completeness
            feature_completeness = valid_features / total_features
            
            return FeatureValidationResult(
                is_valid=len(errors) == 0,
                errors=errors,
                warnings=warnings,
                feature_completeness=feature_completeness
            )
        
        except Exception as e:
            return FeatureValidationResult(
                is_valid=False,
                errors=[f"Validation error: {str(e)}"],
                warnings=[],
                feature_completeness=0.0
            )
    
    async def _get_default_observation(self, symbol: str, timestamp: datetime) -> ObservationSpace:
        """Get default safe observation when extraction fails"""
        return ObservationSpace(
            strategy_features=StrategyFeatures(
                pattern_detected=False,
                pattern_confidence=0.0,
                signal_type=SignalType.HOLD,
                signal_strength=0.0,
                adx_value=25.0  # Neutral ADX
            ),
            market_features=MarketFeatures(
                rsi_value=50.0,  # Neutral RSI
                volume_ratio=1.0,  # Normal volume
                current_price=100.0  # Default price
            ),
            portfolio_state=PortfolioState(
                position_size=0.0,
                unrealized_pnl=0.0,
                available_capital=100000.0
            ),
            timestamp=timestamp,
            symbol=symbol
        )
    
    def get_feature_statistics(self, lookback_count: int = 100) -> FeatureMetrics:
        """Get statistics about recent feature distributions for monitoring"""
        try:
            if not self.feature_history:
                return FeatureMetrics(
                    feature_names=[],
                    feature_means=[],
                    feature_stds=[],
                    missing_values={},
                    outliers={}
                )
            
            # Get recent features
            recent_features = self.feature_history[-lookback_count:]
            
            # Convert to arrays for analysis
            feature_arrays = [obs.to_array() for obs in recent_features]
            feature_matrix = np.array(feature_arrays)
            
            # Feature names
            feature_names = [
                'pattern_detected', 'pattern_confidence', 'signal_type_encoded',
                'signal_strength', 'adx_normalized', 'rsi_normalized',
                'volume_ratio_normalized', 'price_normalized', 'position_normalized',
                'pnl_normalized', 'capital_normalized'
            ]
            
            # Calculate statistics
            feature_means = np.mean(feature_matrix, axis=0).tolist()
            feature_stds = np.std(feature_matrix, axis=0).tolist()
            
            # Count missing values (NaN or inf)
            missing_values = {}
            for i, name in enumerate(feature_names):
                missing_count = np.sum(~np.isfinite(feature_matrix[:, i]))
                if missing_count > 0:
                    missing_values[name] = missing_count
            
            # Count outliers (values beyond 3 standard deviations)
            outliers = {}
            for i, name in enumerate(feature_names):
                mean_val = feature_means[i]
                std_val = feature_stds[i]
                if std_val > 0:
                    outlier_count = np.sum(np.abs(feature_matrix[:, i] - mean_val) > 3 * std_val)
                    if outlier_count > 0:
                        outliers[name] = outlier_count
            
            return FeatureMetrics(
                feature_names=feature_names,
                feature_means=feature_means,
                feature_stds=feature_stds,
                missing_values=missing_values,
                outliers=outliers
            )
        
        except Exception as e:
            logger.error(f"Feature statistics calculation failed", error=str(e))
            return FeatureMetrics(
                feature_names=[],
                feature_means=[],
                feature_stds=[],
                missing_values={'error': str(e)},
                outliers={}
            )
    
    async def get_feature_analysis_report(self, symbol: str) -> Dict[str, Any]:
        """Get comprehensive feature analysis report for debugging"""
        try:
            # Get current features
            current_observation = await self.extract_features(symbol)
            
            # Validate current features
            validation_result = await self._detailed_feature_validation(current_observation)
            
            # Get feature statistics
            feature_stats = self.get_feature_statistics()
            
            # Get strategy intelligence summary
            strategy_summary = await strategy_intelligence.get_strategy_summary(symbol)
            
            # Get market analysis
            rsi_analysis = await rsi_processor.get_rsi_analysis(symbol)
            volume_analysis = await volume_processor.get_volume_analysis(symbol)
            
            return {
                'symbol': symbol,
                'timestamp': datetime.now().isoformat(),
                'current_features': current_observation.to_dict(),
                'feature_validation': {
                    'is_valid': validation_result.is_valid,
                    'completeness': validation_result.feature_completeness,
                    'errors': validation_result.errors,
                    'warnings': validation_result.warnings
                },
                'feature_statistics': {
                    'history_size': len(self.feature_history),
                    'cache_size': len(self.feature_cache),
                    'feature_means': feature_stats.feature_means,
                    'feature_stds': feature_stats.feature_stds,
                    'missing_values': feature_stats.missing_values,
                    'outliers': feature_stats.outliers
                },
                'component_analysis': {
                    'strategy_intelligence': strategy_summary,
                    'rsi_analysis': rsi_analysis,
                    'volume_analysis': volume_analysis
                }
            }
        
        except Exception as e:
            logger.error(f"Feature analysis report failed for {symbol}", error=str(e))
            return {'symbol': symbol, 'error': str(e)}


# Global instance for use throughout the application
feature_pipeline = FeaturePipeline()