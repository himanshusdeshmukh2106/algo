#!/usr/bin/env python3
"""
Comprehensive RL Training Loop for NIFTY 50 Strategy

This script trains the RL agent on the specific 3-candle consolidation strategy
across multiple symbols and longer timeframes, then adapts the strategy based on results.
"""

import asyncio
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
import sys
from typing import List, Dict, Any

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings
from app.core.logging import get_logger
from app.services.zerodha_client import ZerodhaKiteClient, ZerodhaCredentials
from app.services.zerodha_market_data import ZerodhaMarketDataProvider
from app.rl_core.ppo_agent import PPOTradingAgent
from app.rl_core.base_types import TrainingConfig, EnvironmentConfig
from app.rl_core.strategy_learner import strategy_learner

# Import the real data training components
from scripts.run_rl_with_real_data import RealDataRLTrainer, RealDataTradingEnvironment

logger = get_logger(__name__)

class MultiSymbolStrategyTrainer:
    """Train RL strategy across multiple symbols with adaptive learning"""
    
    def __init__(self, symbols: List[str]):
        self.symbols = symbols
        self.training_results_by_symbol: Dict[str, List[Dict[str, Any]]] = {}
        self.strategy_learner = strategy_learner
        
    async def initialize_strategy_parameters(self):
        """Initialize strategy parameters for all symbols"""
        await self.strategy_learner.initialize_strategy_parameters(self.symbols)
        logger.info(f"Initialized strategy parameters for {len(self.symbols)} symbols")
    
    async def train_single_symbol(self, symbol: str, days: int = 30, episodes: int = 5) -> bool:
        """Train RL agent on a single symbol"""
        try:
            logger.info(f"Starting training for {symbol}")
            
            # Create trainer for this symbol
            trainer = RealDataRLTrainer(symbol)
            
            # Run training
            success = await trainer.train_with_real_data(days=days, episodes=episodes)
            
            if success:
                # Store results
                self.training_results_by_symbol[symbol] = trainer.training_results
                logger.info(f"Training completed successfully for {symbol}")
                return True
            else:
                logger.error(f"Training failed for {symbol}")
                return False
                
        except Exception as e:
            logger.error(f"Training failed for {symbol}: {e}")
            return False
    
    async def run_multi_symbol_training(self, 
                                      days_per_symbol: int = 30, 
                                      episodes_per_symbol: int = 5,
                                      learning_cycles: int = 3) -> Dict[str, Any]:
        """Run training across multiple symbols with adaptive learning"""
        try:
            logger.info(f"Starting multi-symbol training loop")
            logger.info(f"Symbols: {self.symbols}")
            logger.info(f"Days per symbol: {days_per_symbol}")
            logger.info(f"Episodes per symbol: {episodes_per_symbol}")
            logger.info(f"Learning cycles: {learning_cycles}")
            
            # Initialize strategy parameters
            await self.initialize_strategy_parameters()
            
            overall_results = {
                'cycles_completed': 0,
                'total_symbols_trained': 0,
                'symbol_results': {},
                'strategy_adjustments': []
            }
            
            # Run multiple learning cycles
            for cycle in range(learning_cycles):
                logger.info(f"=== Starting Learning Cycle {cycle + 1}/{learning_cycles} ===")
                
                cycle_results = {}
                
                # Train each symbol
                for symbol in self.symbols:
                    logger.info(f"Training symbol {symbol} in cycle {cycle + 1}")
                    
                    success = await self.train_single_symbol(
                        symbol, 
                        days=days_per_symbol, 
                        episodes=episodes_per_symbol
                    )
                    
                    if success:
                        cycle_results[symbol] = self.training_results_by_symbol.get(symbol, [])
                        overall_results['total_symbols_trained'] += 1
                        logger.info(f"Completed training for {symbol} in cycle {cycle + 1}")
                    else:
                        logger.error(f"Failed to train {symbol} in cycle {cycle + 1}")
                        cycle_results[symbol] = []
                
                # Run learning cycle for all symbols with results
                if cycle_results:
                    logger.info(f"Running strategy learning cycle for all symbols")
                    learning_results = await self.strategy_learner.run_batch_learning_cycle(cycle_results)
                    
                    # Store learning results
                    overall_results['symbol_results'][f'cycle_{cycle + 1}'] = {
                        'training_results': cycle_results,
                        'learning_results': learning_results
                    }
                    
                    # Log adjustments made
                    for symbol, result in learning_results.items():
                        if result.get('status') == 'completed':
                            adjustment = result.get('adjustment', {})
                            logger.info(f"Strategy adjustments for {symbol}:")
                            logger.info(f"  Consolidation multiplier: {adjustment.get('consolidation_threshold_multiplier', 1.0):.2f}")
                            logger.info(f"  ADX threshold: {adjustment.get('adx_min_threshold', 22.0):.1f}")
                            logger.info(f"  Risk-reward ratio: {adjustment.get('risk_reward_ratio', 2.0):.1f}")
                            
                            overall_results['strategy_adjustments'].append({
                                'cycle': cycle + 1,
                                'symbol': symbol,
                                'adjustment': adjustment
                            })
                
                overall_results['cycles_completed'] = cycle + 1
                
                # Save intermediate results
                await self.save_intermediate_results(overall_results, cycle + 1)
                
                logger.info(f"=== Completed Learning Cycle {cycle + 1}/{learning_cycles} ===")
            
            # Generate final summary
            await self.generate_final_summary(overall_results)
            
            return overall_results
            
        except Exception as e:
            logger.error(f"Multi-symbol training failed: {e}")
            return {'error': str(e), 'status': 'failed'}
    
    async def save_intermediate_results(self, results: Dict[str, Any], cycle: int):
        """Save intermediate training results"""
        try:
            # Create results directory
            results_dir = Path("training_results") / "multi_symbol_training"
            results_dir.mkdir(parents=True, exist_ok=True)
            
            # Save results for this cycle
            cycle_file = results_dir / f"cycle_{cycle}_results.json"
            with open(cycle_file, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            
            logger.info(f"Saved intermediate results for cycle {cycle} to {cycle_file}")
            
        except Exception as e:
            logger.error(f"Failed to save intermediate results for cycle {cycle}: {e}")
    
    async def generate_final_summary(self, results: Dict[str, Any]):
        """Generate comprehensive final summary"""
        try:
            logger.info("=" * 60)
            logger.info("MULTI-SYMBOL RL STRATEGY TRAINING SUMMARY")
            logger.info("=" * 60)
            
            logger.info(f"Total Learning Cycles: {results['cycles_completed']}")
            logger.info(f"Total Symbols Trained: {results['total_symbols_trained']}")
            logger.info(f"Symbols: {', '.join(self.symbols)}")
            
            # Performance summary
            total_episodes = 0
            total_pnl = 0.0
            total_trades = 0
            
            for cycle_key, cycle_data in results['symbol_results'].items():
                for symbol, symbol_results in cycle_data['training_results'].items():
                    total_episodes += len(symbol_results)
                    total_trades += sum(r.get('total_trades', 0) for r in symbol_results)
                    total_pnl += sum(r.get('profit_loss', 0) for r in symbol_results)
            
            logger.info(f"Total Episodes: {total_episodes}")
            logger.info(f"Total Trades: {total_trades}")
            logger.info(f"Total PnL: {total_pnl:+.2f}")
            logger.info(f"Average PnL per Trade: {total_pnl/max(1, total_trades):+.2f}")
            
            # Strategy adjustments summary
            if results['strategy_adjustments']:
                logger.info("\nStrategy Adjustments Made:")
                for adjustment in results['strategy_adjustments']:
                    adj_data = adjustment['adjustment']
                    logger.info(f"  Cycle {adjustment['cycle']} - {adjustment['symbol']}:")
                    logger.info(f"    Consolidation: {adj_data.get('consolidation_threshold_multiplier', 1.0):.2f}x")
                    logger.info(f"    ADX Threshold: {adj_data.get('adx_min_threshold', 22.0):.1f}")
                    logger.info(f"    Risk-Reward: {adj_data.get('risk_reward_ratio', 2.0):.1f}")
            
            logger.info("=" * 60)
            
            # Save final summary
            results_dir = Path("training_results") / "multi_symbol_training"
            summary_file = results_dir / "final_summary.json"
            with open(summary_file, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            
            logger.info(f"Final summary saved to {summary_file}")
            
        except Exception as e:
            logger.error(f"Failed to generate final summary: {e}")

async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Train RL strategy across multiple NIFTY 50 symbols with adaptive learning",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--symbols',
        nargs='+',
        default=['RELIANCE', 'HDFCBANK', 'INFY', 'ICICIBANK', 'TCS'],
        help='Stock symbols to train (default: major NIFTY 50 stocks)'
    )
    
    parser.add_argument(
        '--days',
        type=int,
        default=30,
        help='Number of days of historical data per symbol (default: 30)'
    )
    
    parser.add_argument(
        '--episodes',
        type=int,
        default=5,
        help='Number of training episodes per symbol (default: 5)'
    )
    
    parser.add_argument(
        '--cycles',
        type=int,
        default=3,
        help='Number of learning cycles (default: 3)'
    )
    
    parser.add_argument(
        '--all-nifty50',
        action='store_true',
        help='Train on all 50 NIFTY 50 stocks instead of specified symbols'
    )
    
    args = parser.parse_args()
    
    try:
        # Determine symbols to train on
        if args.all_nifty50:
            symbols = settings.nifty50_symbols_list
            logger.info(f"Training on all {len(symbols)} NIFTY 50 stocks")
        else:
            symbols = args.symbols
            logger.info(f"Training on specified symbols: {symbols}")
        
        # Create trainer
        trainer = MultiSymbolStrategyTrainer(symbols)
        
        # Run multi-symbol training
        results = await trainer.run_multi_symbol_training(
            days_per_symbol=args.days,
            episodes_per_symbol=args.episodes,
            learning_cycles=args.cycles
        )
        
        if 'error' not in results:
            logger.info("Multi-symbol strategy training completed successfully!")
            return 0
        else:
            logger.error("Multi-symbol strategy training failed!")
            return 1
        
    except KeyboardInterrupt:
        print("\nTraining cancelled by user")
        return 130
    except Exception as e:
        logger.error(f"Training failed: {e}")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)