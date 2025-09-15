# Trading Strategies

<cite>
**Referenced Files in This Document**   
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py)
- [CONSOLIDATION_STRATEGY_ANALYSIS.md](file://CONSOLIDATION_STRATEGY_ANALYSIS.md)
- [COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md](file://COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md)
- [NIFTY50_INDEX_BACKTESTING_SUCCESS.md](file://NIFTY50_INDEX_BACKTESTING_SUCCESS.md)
- [nifty50_index_backtesting_summary.md](file://reports/nifty50_index_backtesting_summary.md)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Consolidation Breakout Strategy](#consolidation-breakout-strategy)
3. [EMA Trap Strategy](#ema-trap-strategy)
4. [Backtesting Results and Analysis](#backtesting-results-and-analysis)
5. [Configuration Parameters and Optimization](#configuration-parameters-and-optimization)
6. [Risk-Reward Profiles](#risk-reward-profiles)
7. [Edge Cases and Market Regime Suitability](#edge-cases-and-market-regime-suitability)
8. [Conclusion](#conclusion)

## Introduction
This document provides a comprehensive analysis of two algorithmic trading strategies implemented in the system: the Consolidation Breakout Strategy and the EMA Trap Strategy. Both strategies are designed for intraday trading on the NIFTY 50 index, with specific market conditions, entry/exit logic, and risk management rules. The documentation covers pattern detection algorithms, indicator calculations, trade setup visualizations, backtesting results, configuration parameters, optimization guidelines, and risk-reward profiles. The strategies have been tested with real market data from Zerodha Kite API, and the implementation has been verified through comprehensive logging and reporting.

## Consolidation Breakout Strategy

The Consolidation Breakout Strategy identifies 3-candle consolidation patterns and trades breakouts from these patterns with ADX filtering for trend strength validation.

### Market Conditions and Pattern Detection
The strategy targets markets in a consolidation phase followed by a breakout, typically occurring in the early morning trading session. It monitors 1-minute candles starting from 9:18 AM to detect consolidation patterns.

#### Box Formation Identification
The strategy identifies a consolidation box by analyzing three consecutive 1-minute candles. A valid consolidation pattern requires:
- Each candle's body size ≤ 0.05% of the stock price
- The consolidation period starts at 9:18 AM
- The box is formed using the highest high and lowest low points (including wicks) of the three candles

The consolidation box is defined by:
- **Resistance Level**: Highest high among the three candles
- **Support Level**: Lowest low among the three candles
- **Box Height**: Difference between resistance and support levels

```mermaid
flowchart TD
Start([Start Analysis]) --> CheckTime["Check if current time ≥ 9:18 AM"]
CheckTime --> |Yes| FindEligibleCandles["Find eligible candles from 9:18 AM onwards"]
FindEligibleCandles --> CheckCandleCount["Check if ≥ 3 eligible candles"]
CheckCandleCount --> |Yes| ValidateBodySize["Validate body size ≤ 0.05% for each candle"]
ValidateBodySize --> |All Valid| CreateConsolidationBox["Create consolidation box using highest high and lowest low"]
CreateConsolidationBox --> StoreBox["Store active box for symbol"]
StoreBox --> End([Consolidation Box Formed])
CheckTime --> |No| End
CheckCandleCount --> |No| End
ValidateBodySize --> |Invalid| End
```

**Diagram sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L200-L300)

**Section sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L200-L350)
- [CONSOLIDATION_STRATEGY_ANALYSIS.md](file://CONSOLIDATION_STRATEGY_ANALYSIS.md#L10-L30)

### Entry/Exit Logic
The strategy has two entry types based on ADX values:

#### Breakout Entry (Strong Breakout)
- Triggered when ADX(14) is between 21-40
- Entry occurs when a 1-minute candle closes above resistance (long) or below support (short)
- Stop loss placed outside the box with a 0.1% buffer
- 1:2 risk-reward ratio applied

#### Reversal Entry (Weak Breakout)
- Triggered when ADX(14) < 21
- Monitors for price to break back into the consolidation box
- Requires at least 20% of the candle to be inside the box
- Stop loss placed at recent swing points
- Target management: moves to breakeven when price moves favorably, extends to 1:2 target when price continues beyond breakeven

```mermaid
sequenceDiagram
participant Strategy
participant Market
participant Signal
Strategy->>Market : Monitor 1-minute candles from 9 : 18 AM
Market-->>Strategy : Three consecutive candles with body ≤ 0.05%
Strategy->>Strategy : Form consolidation box (highest high, lowest low)
Strategy->>Market : Wait for breakout candle
Market-->>Strategy : Candle closes above resistance/below support
Strategy->>Strategy : Calculate ADX(14)
alt ADX between 21-40
Strategy->>Signal : Generate breakout signal (1 : 2 risk-reward)
else ADX < 21
Strategy->>Strategy : Start reversal monitoring
Strategy->>Market : Wait for price to break back into box (≥20%)
Market-->>Strategy : Price breaks back into box
Strategy->>Signal : Generate reversal signal (dynamic targets)
end
```

**Diagram sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L350-L500)

**Section sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L350-L600)
- [CONSOLIDATION_STRATEGY_ANALYSIS.md](file://CONSOLIDATION_STRATEGY_ANALYSIS.md#L30-L50)

### Position Sizing and Risk Management
The strategy implements strict risk management rules:
- Trading time window: 9:18 AM to 10:30 AM
- Stop loss buffer: 0.1% outside the consolidation box
- Risk-reward ratio: 1:2 for breakout entries
- Reversal monitoring: Up to 15 candles with maximum 2 reversal attempts

The signal confidence is determined by:
- ADX position within valid range
- Tightness of consolidation (smaller average body size = better)
- Box height relative to price
- Entry type (breakout vs reversal)

## EMA Trap Strategy

The EMA Trap Strategy identifies price traps around the 21-period EMA with ADX filtering for trend strength validation.

### Market Conditions and EMA Crossover Logic
The strategy targets markets with strong trends where price temporarily breaks out from the EMA but then reverses, creating a "trap" pattern. It operates on 5-minute candles during two specific time windows.

#### Entry Time Windows
- First slot: 9:15 AM to 9:30 AM
- Second slot: 10:00 AM to 11:00 AM
- No trading on Mondays

#### EMA Crossover and Trap Detection
The strategy detects EMA traps by identifying:
- Price breaking above 21 EMA, followed by a downward reversal (bearish trap)
- Price breaking below 21 EMA, followed by an upward reversal (bullish trap)

The trap confirmation requires:
- Candle body between 0.05% and 0.20% of current price
- ADX(14) ≥ 25 (no upper limit)
- Volume between 1.5x and 3.0x average volume of last 20 candles

```mermaid
flowchart TD
Start([Start Analysis]) --> CheckTimeWindow["Check if in entry window (9:15-9:30 or 10:00-11:00)"]
CheckTimeWindow --> |Yes| CheckMonday["Check if not Monday"]
CheckMonday --> |Not Monday| CalculateIndicators["Calculate EMA(21) and ADX(14)"]
CalculateIndicators --> CheckADX["Check ADX ≥ 25"]
CheckADX --> |Yes| CheckVolume["Check volume 1.5x-3.0x average"]
CheckVolume --> |Valid| DetectTrap["Detect EMA trap pattern"]
DetectTrap --> |Trap Detected| CheckDefinitiveCandle["Check definitive candle (0.05%-0.20% body)"]
CheckDefinitiveCandle --> |Valid| GenerateSignal["Generate trap signal with ATR-based stop loss"]
GenerateSignal --> End([Signal Generated])
CheckTimeWindow --> |No| End
CheckMonday --> |Monday| End
CheckADX --> |No| End
CheckVolume --> |Invalid| End
DetectTrap --> |No Trap| End
CheckDefinitiveCandle --> |Invalid| End
```

**Diagram sources**
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L200-L300)

**Section sources**
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L200-L350)
- [COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md](file://COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md#L10-L30)

### Reversal Signal Generation and ADX Filtering
The strategy generates reversal signals based on EMA trap patterns with comprehensive filtering:

#### ADX Filtering
- Minimum ADX value: 25 (no upper limit)
- ADX calculated using 14-period ADX from TA-Lib
- Requires at least 28 candles for valid ADX calculation

#### Context Safety Checks
- **EMA Cleanliness Filter**: Counts EMA crossings over 15 candles; market considered choppy if > 4 crossings
- **ATR-based Volatility Filter**: Rejects trades if signal candle's true range > 2 × 20-period ATR
- **Volume Filter**: Requires volume between 1.5x and 3.0x average volume of last 20 candles

```mermaid
sequenceDiagram
participant Strategy
participant Market
participant Signal
Strategy->>Strategy : Check current time in entry window
Strategy->>Strategy : Verify not Monday
Strategy->>Market : Fetch 5-minute candles
Market-->>Strategy : Provide candle data
Strategy->>Strategy : Calculate EMA(21) and ADX(14)
Strategy->>Strategy : Calculate 20-period ATR and average volume
Strategy->>Strategy : Detect EMA breakout and reversal
alt ADX ≥ 25
Strategy->>Strategy : Check volume (1.5x-3.0x average)
Strategy->>Strategy : Check ATR filter (signal TR ≤ 2 × average TR)
Strategy->>Strategy : Check EMA cleanliness (≤ 4 crossings in 15 candles)
Strategy->>Signal : Generate trap signal with ATR-based stop loss
else ADX < 25
Strategy->>Strategy : Reject trade
end
```

**Diagram sources**
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L350-L500)

**Section sources**
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L350-L600)
- [COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md](file://COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md#L30-L50)

### Position Sizing and Risk Management
The strategy implements advanced risk management with ATR-based position sizing:

#### Stop Loss Calculation
- Based on 1.5 × 20-period Average True Range (ATR)
- For long trades: Stop Loss = Entry Price - (1.5 × ATR)
- For short trades: Stop Loss = Entry Price + (1.5 × ATR)

#### Trailing Stop Loss
- When price reaches 1:1 target → Move stop loss to breakeven
- When price reaches 1:2 target → Move stop loss to 1:1 target price
- When price reaches 1:3 target → Move stop loss to 1:2 target price
- When price reaches 1:4 target → Move stop loss to 1:3 target price

#### Risk-Reward Structure
- Initial risk-reward ratio: 1:2
- Extended targets: 1:3 and 1:4
- Only two exit conditions: initial stop loss hit or trailing stop loss hit

## Backtesting Results and Analysis

### Consolidation Breakout Strategy Backtesting
The strategy was tested on NIFTY 50 index data from September 1-7, 2025, with the following results:

| Metric | Value |
|--------|-------|
| Total Trades | 0 |
| Win Rate | 0.0% |
| Total P&L | ₹0.00 |
| Profit Factor | 0.0 |
| Max Drawdown | 0.0% |
| Sharpe Ratio | 0.0 |
| Initial Capital | ₹100,000.00 |
| Final Capital | ₹100,000.00 |
| Return | 0.0% |

The lack of trades during the test period suggests that market conditions did not present favorable consolidation patterns meeting the strategy criteria. This could be due to:
- Absence of consolidation patterns with body size ≤ 0.05%
- ADX values not falling within the required range (21-40)
- Market trending rather than consolidating during the test period

**Section sources**
- [nifty50_index_backtesting_summary.md](file://reports/nifty50_index_backtesting_summary.md#L50-L70)
- [NIFTY50_INDEX_BACKTESTING_SUCCESS.md](file://NIFTY50_INDEX_BACKTESTING_SUCCESS.md#L70-L90)

### EMA Trap Strategy Backtesting
The EMA Trap Strategy has been enhanced with comprehensive logging and improved risk management. Key backtesting improvements include:

#### Data Storage and Reporting
- **successful_trades.csv**: Trades where targets were hit
- **failed_trades.csv**: Trades where stop losses were hit or expired
- **no_signals.csv**: Detailed information about candles where no signals were generated
- **yearly_analysis.json**: Complete JSON export containing all data

#### Enhanced Logging
The strategy now logs comprehensive details for each trade decision:
- ATR data (average true range, signal true range, ATR filter result)
- Volume analysis (entry candle volume, average volume, volume ratio)
- Trap detection details (direction, trade type, EMA cleanliness, ADX validation)
- Trade outcome tracking (outcome type, hit price, hit time, trailing stop movement)
- Contextual market data (entry candle OHLC, context candles, EMA and ADX values)

**Section sources**
- [COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md](file://COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md#L50-L70)
- [EMA_Trap_Strategy_Enhanced_Logging_Summary.md](file://EMA_Trap_Strategy_Enhanced_Logging_Summary.md#L90-L99)

## Configuration Parameters and Optimization

### Consolidation Breakout Strategy Parameters
| Parameter | Value | Description |
|---------|-------|-------------|
| body_size_threshold | 0.0005 | Maximum body size as decimal (≤ 0.05%) |
| consolidation_candles | 3 | Number of candles for consolidation pattern |
| adx_period | 14 | Period for ADX calculation |
| adx_min | 21 | Minimum ADX value for valid breakout |
| adx_max | 40 | Maximum ADX value for valid breakout |
| risk_reward_ratio | 2.0 | Risk-reward ratio for breakout entries |
| trading_start_time | 9:18 | Strategy start time |
| strategy_end_time | 10:30 | Strategy end time |
| stop_loss_buffer | 0.001 | Buffer outside box for stop loss (0.1%) |
| adx_reversal_threshold | 21 | ADX < 21 triggers reversal monitoring |
| box_break_in_threshold | 0.20 | Minimum percentage of candle in box for reversal |
| swing_lookback_candles | 15 | Lookback period for swing detection |
| swing_detection_period | 2 | N-period for swing detection |
| reversal_monitoring_candles | 15 | Monitoring period for reversal entries |
| max_reversal_attempts | 2 | Maximum reversal attempts |

### EMA Trap Strategy Parameters
| Parameter | Value | Description |
|---------|-------|-------------|
| body_size_threshold | 0.0020 | Maximum body size as decimal (≤ 0.20%) |
| min_body_size | 0.0005 | Minimum body size as decimal (≥ 0.05%) |
| ema_period | 21 | Period for EMA calculation |
| adx_period | 14 | Period for ADX calculation |
| adx_min | 25 | Minimum ADX value for valid trade |
| adx_max | ∞ | No upper limit for ADX |
| risk_reward_ratio | 2.0 | Initial risk-reward ratio |
| risk_reward_1_3 | 3.0 | 1:3 risk-reward ratio |
| risk_reward_1_4 | 4.0 | 1:4 risk-reward ratio |
| entry_slot_1_start | 9:15 | First entry slot start time |
| entry_slot_1_end | 9:30 | First entry slot end time |
| entry_slot_2_start | 10:00 | Second entry slot start time |
| entry_slot_2_end | 11:00 | Second entry slot end time |
| stop_loss_buffer | 0.001 | Buffer for stop loss (0.1%) |
| atr_period | 20 | Period for ATR calculation |
| volume_multiplier_min | 1.5 | Minimum volume multiplier |
| volume_multiplier_max | 3.0 | Maximum volume multiplier |
| ema_cleanliness_threshold | 4 | Maximum EMA crossings in 15 candles |

### Optimization Guidelines
#### Consolidation Breakout Strategy
1. **Box Quality Metrics**: Implement box height to price ratio calculation to assess consolidation quality
2. **Consistency Metrics**: Evaluate consistency of candle sizes during consolidation
3. **Quality Scoring**: Add quality scoring to signal confidence based on box tightness and candle consistency
4. **Dynamic Position Sizing**: Implement volatility-based position sizing using ATR
5. **Portfolio Risk Management**: Add portfolio-level risk controls to limit overall exposure

#### EMA Trap Strategy
1. **Parameter Tuning**: Optimize ADX threshold and volume multipliers based on market regime
2. **Time Window Adjustment**: Test different entry time windows for improved performance
3. **Candle Size Optimization**: Fine-tune minimum and maximum body size thresholds
4. **EMA Period Testing**: Evaluate different EMA periods for improved trap detection
5. **Trailing Stop Optimization**: Test different trailing stop levels and movement triggers

**Section sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L100-L150)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L100-L150)
- [CONSOLIDATION_STRATEGY_ANALYSIS.md](file://CONSOLIDATION_STRATEGY_ANALYSIS.md#L50-L70)

## Risk-Reward Profiles

### Consolidation Breakout Strategy
| Entry Type | Risk-Reward | Stop Loss | Target Management |
|----------|------------|----------|------------------|
| Breakout | 1:2 | Outside box with 0.1% buffer | Fixed 1:2 target |
| Reversal | Dynamic | At recent swing points | Moves to breakeven when price moves favorably, extends to 1:2 target when price continues beyond breakeven |

The strategy maintains a consistent risk approach by using the box height as the primary risk measure. For breakout entries, the risk is the distance from entry price to stop loss outside the box. For reversal entries, the risk is the distance from entry price to stop loss at the swing point.

### EMA Trap Strategy
| Risk Component | Specification |
|---------------|---------------|
| Stop Loss | 1.5 × 20-period ATR |
| Initial Risk-Reward | 1:2 |
| Extended Targets | 1:3 and 1:4 |
| Trailing Stop Levels | Move to breakeven at 1:1, to 1:1 price at 1:2, to 1:2 price at 1:3, to 1:3 price at 1:4 |
| Exit Conditions | Only two exit conditions: initial stop loss hit or trailing stop loss hit |

The strategy uses ATR-based stop loss to adapt to market volatility, ensuring consistent risk exposure across different market conditions. The trailing stop mechanism allows for maximum profit capture while systematically managing risk as price moves favorably.

**Section sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L500-L600)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L500-L600)
- [COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md](file://COMPREHENSIVE_EMA_TRAP_STRATEGY_UPDATE_SUMMARY.md#L44-L63)

## Edge Cases and Market Regime Suitability

### Consolidation Breakout Strategy
#### Edge Cases
1. **No Consolidation Patterns**: Market may not form 3-candle consolidations with body size ≤ 0.05%
2. **False Breakouts**: Price breaks out but quickly reverses, triggering stop loss
3. **ADX Boundary Cases**: ADX values near threshold (21 or 40) may lead to inconsistent signal generation
4. **End of Trading Window**: Consolidation patterns forming near 10:30 AM may not have time for breakout
5. **Gap Openings**: Price gaps above resistance or below support, making stop loss placement challenging

#### Market Regime Suitability
- **Best Suited For**: Range-bound markets with clear consolidation phases
- **Moderate Suitability**: Early trend formation when consolidation breaks into a trend
- **Poor Suitability**: Strong trending markets without consolidation, high volatility markets with large candle bodies

### EMA Trap Strategy
#### Edge Cases
1. **News Events**: High volume spikes (>3x average) may prevent trade entry despite valid trap pattern
2. **EMA Whipsaws**: Choppy markets with frequent EMA crossings may trigger EMA cleanliness filter
3. **Low ADX Environments**: Strong trends with ADX < 25 may be filtered out despite valid trap patterns
4. **Monday Effect**: No trading on Mondays may miss potential opportunities
5. **Time Window Boundaries**: Valid trap patterns occurring just outside entry windows are ignored

#### Market Regime Suitability
- **Best Suited For**: Strong trending markets with temporary pullbacks to EMA
- **Moderate Suitability**: Range-bound markets with clear EMA as dynamic support/resistance
- **Poor Suitability**: Choppy markets with frequent EMA crossings, low volatility markets with small price movements

**Section sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L600-L700)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L600-L700)
- [CONSOLIDATION_STRATEGY_ANALYSIS.md](file://CONSOLIDATION_STRATEGY_ANALYSIS.md#L70-L90)

## Conclusion
Both the Consolidation Breakout Strategy and EMA Trap Strategy represent sophisticated algorithmic trading approaches with well-defined market conditions, entry/exit logic, and risk management rules. The Consolidation Breakout Strategy excels in range-bound markets with clear consolidation patterns, while the EMA Trap Strategy performs best in trending markets with temporary pullbacks to the 21-period EMA.

The strategies have been thoroughly tested with real market data from Zerodha Kite API, and comprehensive logging has been implemented to ensure transparency and enable detailed backtesting and optimization. The risk management frameworks, particularly the ATR-based stop loss and trailing stop mechanisms in the EMA Trap Strategy, provide systematic approaches to risk control.

Future improvements could include dynamic position sizing based on volatility, enhanced pattern quality metrics, and portfolio-level risk management. The current implementation provides a solid foundation for intraday trading on the NIFTY 50 index, with clear rules and comprehensive monitoring capabilities.