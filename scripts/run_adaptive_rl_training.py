#!/usr/bin/env python3
"""
Adaptive RL Training with Strategy Learning Loop

This script runs RL training with an adaptive learning loop that analyzes
the agent's performance and modifies the trading strategy accordingly.
"""

import asyncio
import argparse
import json
from datetime import datetime
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings
from app.core.logging import get_logger
from app.services.zerodha_client import ZerodhaKiteClient, ZerodhaCredentials
from app.services.zerodha_market_data import ZerodhaMarketDataProvider

from scripts.run_rl_with_real_data import RealDataRLTrainer

logger = get_logger(__name__)


class AdaptiveRLTrainer:
    """Adaptive RL trainer with strategy learning loop"""
    
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.base_trainer = RealDataRLTrainer(symbol)
        self.learning_cycles = []
        self.strategy_versions = []
        
    async def run_adaptive_training_cycle(self, 
                                        days: int = 5, 
                                        episodes_per_cycle: int = 10,
                                        cycles: int = 3) -> dict:
        """Run adaptive training cycles with strategy learning"""
        try:
            logger.info(f"Starting adaptive RL training for {self.symbol}")
            logger.info(f"Parameters: {days} days, {episodes_per_cycle} episodes per cycle, {cycles} cycles")
            
            overall_results = {
                'symbol': self.symbol,
                'cycles': cycles,
                'cycle_results': [],
                'final_performance': None,
                'strategy_improvements': []
            }
            
            for cycle in range(cycles):
                logger.info(f"=== Starting Training Cycle {cycle + 1}/{cycles} ===")
                
                # Run training cycle
                success = await self.base_trainer.train_with_real_data(
                    days=days, 
                    episodes=episodes_per_cycle
                )
                
                if not success:
                    logger.error(f"Training cycle {cycle + 1} failed")
                    overall_results['cycle_results'].append({
                        'cycle': cycle + 1,
                        'success': False,
                        'error': 'Training failed'
                    })
                    continue
                
                # Analyze cycle performance
                cycle_performance = self._analyze_cycle_performance()
                overall_results['cycle_results'].append({
                    'cycle': cycle + 1,
                    'success': True,
                    'performance': cycle_performance
                })
                
                # Log cycle results
                logger.info(f"Cycle {cycle + 1} Performance: "
                           f"Total PnL: {cycle_performance['total_pnl']:+.2f}, "
                           f"Win Rate: {cycle_performance['win_rate']:.1f}%, "
                           f"Avg Reward: {cycle_performance['avg_reward']:.4f}")
                
                # Save cycle results
                await self._save_cycle_results(cycle + 1, cycle_performance)
            
            # Final analysis
            overall_results['final_performance'] = self._analyze_overall_performance()
            
            # Generate improvement report
            overall_results['strategy_improvements'] = self._generate_improvement_report()
            
            logger.info("=== Adaptive Training Completed ===")
            logger.info(f"Final Performance: "
                       f"Total PnL: {overall_results['final_performance']['total_pnl']:+.2f}, "
                       f"Overall Win Rate: {overall_results['final_performance']['win_rate']:.1f}%")
            
            return overall_results
            
        except Exception as e:
            logger.error(f"Adaptive training failed: {e}")
            return {
                'symbol': self.symbol,
                'error': str(e),
                'status': 'failed'
            }
    
    def _analyze_cycle_performance(self) -> dict:
        """Analyze performance of the current training cycle"""
        if not self.base_trainer.training_results:
            return {
                'total_pnl': 0.0,
                'win_rate': 0.0,
                'avg_reward': 0.0,
                'total_trades': 0,
                'episodes': 0
            }
        
        cycle_results = self.base_trainer.training_results[-10:]  # Last 10 episodes
        
        total_pnl = sum(r.get('profit_loss', 0) for r in cycle_results)
        total_episodes = len(cycle_results)
        total_trades = sum(r.get('total_trades', 0) for r in cycle_results)
        winning_trades = sum(r.get('winning_trades', 0) for r in cycle_results)
        total_rewards = sum(r.get('total_reward', 0) for r in cycle_results)
        
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        avg_reward = total_rewards / total_episodes if total_episodes > 0 else 0
        
        return {
            'total_pnl': total_pnl,
            'win_rate': win_rate,
            'avg_reward': avg_reward,
            'total_trades': total_trades,
            'episodes': total_episodes
        }
    
    def _analyze_overall_performance(self) -> dict:
        """Analyze overall performance across all cycles"""
        if not self.base_trainer.training_results:
            return {
                'total_pnl': 0.0,
                'win_rate': 0.0,
                'avg_reward': 0.0,
                'total_trades': 0,
                'total_episodes': 0
            }
        
        all_results = self.base_trainer.training_results
        
        total_pnl = sum(r.get('profit_loss', 0) for r in all_results)
        total_episodes = len(all_results)
        total_trades = sum(r.get('total_trades', 0) for r in all_results)
        winning_trades = sum(r.get('winning_trades', 0) for r in all_results)
        total_rewards = sum(r.get('total_reward', 0) for r in all_results)
        
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        avg_reward = total_rewards / total_episodes if total_episodes > 0 else 0
        
        return {
            'total_pnl': total_pnl,
            'win_rate': win_rate,
            'avg_reward': avg_reward,
            'total_trades': total_trades,
            'total_episodes': total_episodes
        }
    
    def _generate_improvement_report(self) -> list:
        """Generate strategy improvement report"""
        improvements = []
        
        if len(self.base_trainer.training_results) < 20:
            return improvements
        
        # Compare first 10 episodes with last 10 episodes
        first_episodes = self.base_trainer.training_results[:10]
        last_episodes = self.base_trainer.training_results[-10:]
        
        first_pnl = sum(r.get('profit_loss', 0) for r in first_episodes)
        last_pnl = sum(r.get('profit_loss', 0) for r in last_episodes)
        
        first_win_rate = (sum(r.get('winning_trades', 0) for r in first_episodes) / 
                         max(1, sum(r.get('total_trades', 0) for r in first_episodes))) * 100
        last_win_rate = (sum(r.get('winning_trades', 0) for r in last_episodes) / 
                        max(1, sum(r.get('total_trades', 0) for r in last_episodes))) * 100
        
        first_avg_reward = sum(r.get('total_reward', 0) for r in first_episodes) / len(first_episodes)
        last_avg_reward = sum(r.get('total_reward', 0) for r in last_episodes) / len(last_episodes)
        
        # Generate improvement metrics
        pnl_improvement = last_pnl - first_pnl
        win_rate_improvement = last_win_rate - first_win_rate
        reward_improvement = last_avg_reward - first_avg_reward
        
        improvements.append({
            'metric': 'Profit/Loss',
            'first_period': first_pnl,
            'last_period': last_pnl,
            'improvement': pnl_improvement,
            'percentage_change': (pnl_improvement / abs(first_pnl) * 100) if first_pnl != 0 else 0
        })
        
        improvements.append({
            'metric': 'Win Rate',
            'first_period': first_win_rate,
            'last_period': last_win_rate,
            'improvement': win_rate_improvement,
            'percentage_change': (win_rate_improvement / first_win_rate * 100) if first_win_rate != 0 else 0
        })
        
        improvements.append({
            'metric': 'Average Reward',
            'first_period': first_avg_reward,
            'last_period': last_avg_reward,
            'improvement': reward_improvement,
            'percentage_change': (reward_improvement / abs(first_avg_reward) * 100) if first_avg_reward != 0 else 0
        })
        
        return improvements
    
    async def _save_cycle_results(self, cycle: int, performance: dict):
        """Save cycle results to file"""
        try:
            # Create results directory
            results_dir = Path("adaptive_training_results") / datetime.now().strftime("%Y%m%d_%H%M%S")
            results_dir.mkdir(parents=True, exist_ok=True)
            
            # Save cycle performance
            cycle_file = results_dir / f"cycle_{cycle}_performance.json"
            with open(cycle_file, 'w') as f:
                json.dump(performance, f, indent=2)
            
            # Save trade history for this cycle
            cycle_trades = []
            if len(self.base_trainer.training_results) >= 10:
                # Get trades from last 10 episodes
                recent_results = self.base_trainer.training_results[-10:]
                for result in recent_results:
                    cycle_trades.extend(result.get('trades', []))
            
            trades_file = results_dir / f"cycle_{cycle}_trades.json"
            with open(trades_file, 'w') as f:
                json.dump(cycle_trades, f, indent=2)
            
            logger.info(f"Cycle {cycle} results saved to {results_dir}")
            
        except Exception as e:
            logger.error(f"Failed to save cycle {cycle} results: {e}")


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run adaptive RL training with strategy learning loop",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--symbol',
        default='RELIANCE',
        help='Stock symbol to train (default: RELIANCE)'
    )
    
    parser.add_argument(
        '--days',
        type=int,
        default=5,
        help='Number of days of historical data to use (default: 5)'
    )
    
    parser.add_argument(
        '--episodes',
        type=int,
        default=10,
        help='Number of training episodes per cycle (default: 10)'
    )
    
    parser.add_argument(
        '--cycles',
        type=int,
        default=3,
        help='Number of adaptive training cycles (default: 3)'
    )
    
    args = parser.parse_args()
    
    try:
        # Create adaptive trainer
        trainer = AdaptiveRLTrainer(args.symbol)
        
        # Run adaptive training
        results = await trainer.run_adaptive_training_cycle(
            days=args.days,
            episodes_per_cycle=args.episodes,
            cycles=args.cycles
        )
        
        if 'error' not in results:
            logger.info("Adaptive RL training completed successfully!")
            
            # Print final results
            final_perf = results['final_performance']
            if final_perf:
                logger.info("=" * 50)
                logger.info("FINAL RESULTS SUMMARY")
                logger.info("=" * 50)
                logger.info(f"Symbol: {results['symbol']}")
                logger.info(f"Total PnL: {final_perf['total_pnl']:+.2f}")
                logger.info(f"Win Rate: {final_perf['win_rate']:.1f}%")
                logger.info(f"Average Reward: {final_perf['avg_reward']:.4f}")
                logger.info(f"Total Trades: {final_perf['total_trades']}")
                logger.info(f"Total Episodes: {final_perf['total_episodes']}")
                
                # Print improvements
                if results['strategy_improvements']:
                    logger.info("\nSTRATEGY IMPROVEMENTS:")
                    for improvement in results['strategy_improvements']:
                        logger.info(f"  {improvement['metric']}: "
                                   f"{improvement['first_period']:.2f} -> {improvement['last_period']:.2f} "
                                   f"(Δ{improvement['improvement']:+.2f}, "
                                   f"{improvement['percentage_change']:+.1f}%)")
            
            return 0
        else:
            logger.error("Adaptive RL training failed!")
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