"""
Zerodha Order Management System for the NIFTY 50 Trading System

This module handles order placement, modification, and tracking through
Zerodha Kite API with comprehensive error handling and risk management.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from decimal import Decimal
from enum import Enum
from dataclasses import dataclass, field
import uuid

from app.services.zerodha_client import (
    ZerodhaKiteClient, KiteOrderType, KiteTransactionType, 
    KiteProductType, KiteOrderStatus, get_zerodha_client
)
from app.models.schemas import (
    TradingSignalSchema, TradeSchema, SignalType, TradeStatus,
    ExitReason, SignalType
)
from app.core.logging import get_logger, log_exception, ErrorHandler, PerformanceMonitor, log_trading_event
from app.core.error_handling import (
    error_recovery_manager, ErrorCategory, ErrorSeverity,
    with_retry, RetryConfig, safe_execute_async
)
from app.core.config import settings

logger = get_logger(__name__)

# Order management retry configuration
ORDER_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    base_delay=0.5,
    max_delay=3.0,
    exponential_base=2.0
)

class OrderSide(Enum):
    """Order side mapping"""
    BUY = "BUY"
    SELL = "SELL"

@dataclass
class OrderRequest:
    """Order request data structure"""
    symbol: str
    transaction_type: KiteTransactionType
    quantity: int
    order_type: KiteOrderType = KiteOrderType.MARKET
    product: KiteProductType = KiteProductType.MIS
    price: Optional[float] = None
    trigger_price: Optional[float] = None
    tag: Optional[str] = None
    trade_id: Optional[str] = None

@dataclass
class OrderResponse:
    """Order response data structure"""
    order_id: Optional[str]
    status: str
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    error: Optional[str] = None

@dataclass
class ZerodhaOrder:
    """Zerodha order tracking data"""
    order_id: str
    symbol: str
    transaction_type: str
    quantity: int
    order_type: str
    product: str
    status: str
    price: Optional[float] = None
    trigger_price: Optional[float] = None
    filled_quantity: int = 0
    pending_quantity: int = 0
    average_price: Optional[float] = None
    order_timestamp: Optional[datetime] = None
    exchange_timestamp: Optional[datetime] = None
    tag: Optional[str] = None
    trade_id: Optional[str] = None

class ZerodhaOrderManager:
    """Comprehensive Zerodha order management system"""
    
    def __init__(self, zerodha_client: ZerodhaKiteClient):
        self.zerodha_client = zerodha_client
        self.error_handler = ErrorHandler(logger, "ZerodhaOrderManager")
        
        # Order tracking
        self.active_orders: Dict[str, ZerodhaOrder] = {}
        self.completed_orders: Dict[str, ZerodhaOrder] = {}
        self.order_trade_mapping: Dict[str, str] = {}  # order_id -> trade_id
        
        # Risk management
        self.daily_order_count = 0
        self.daily_order_limit = 100
        self.order_rate_limiter = asyncio.Semaphore(5)  # Max 5 concurrent orders
        
        # Monitoring
        self.last_order_sync = None
        self.order_sync_interval = timedelta(minutes=1)
        
    async def place_order_from_signal(self, signal: TradingSignalSchema, trade_id: str) -> OrderResponse:
        """Place order based on trading signal"""
        try:
            # Determine transaction type based on signal
            if signal.signal_type in [SignalType.BREAKOUT_LONG, SignalType.REVERSAL_LONG]:
                transaction_type = KiteTransactionType.BUY
            else:
                transaction_type = KiteTransactionType.SELL
            
            # Calculate quantity based on position sizing
            quantity = await self._calculate_position_size(signal)
            
            if quantity <= 0:
                return OrderResponse(
                    order_id=None,
                    status="REJECTED",
                    message="Invalid quantity calculated",
                    error="Position size calculation failed"
                )
            
            # Create order request
            order_request = OrderRequest(
                symbol=signal.symbol,
                transaction_type=transaction_type,
                quantity=quantity,
                order_type=KiteOrderType.MARKET,  # Market order for immediate execution
                product=KiteProductType.MIS,     # Intraday product
                tag=f"AUTO_{trade_id[:8]}",      # Tag for tracking
                trade_id=trade_id
            )
            
            # Place the order
            return await self.place_order(order_request)
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.HIGH,
                "ZerodhaOrderManager", "place_order_from_signal",
                {
                    "signal_symbol": signal.symbol,
                    "signal_type": signal.signal_type.value,
                    "trade_id": trade_id
                }
            )
            
            return OrderResponse(
                order_id=None,
                status="ERROR",
                message="Failed to place order",
                error=str(e)
            )
    
    async def place_order(self, order_request: OrderRequest) -> OrderResponse:
        """Place order with comprehensive error handling and validation"""
        
        async def _place_order_operation():
            # Check daily order limits
            if self.daily_order_count >= self.daily_order_limit:
                raise ValueError(f"Daily order limit exceeded: {self.daily_order_limit}")
            
            # Validate order request
            validation_error = await self._validate_order_request(order_request)
            if validation_error:
                raise ValueError(f"Order validation failed: {validation_error}")
            
            async with self.order_rate_limiter:
                with PerformanceMonitor(logger, "place_order") as monitor:
                    # Place order through Zerodha client
                    order_id = await self.zerodha_client.place_order(
                        symbol=order_request.symbol,
                        transaction_type=order_request.transaction_type,
                        quantity=order_request.quantity,
                        order_type=order_request.order_type,
                        product=order_request.product,
                        price=order_request.price,
                        trigger_price=order_request.trigger_price,
                        tag=order_request.tag
                    )
                    
                    if order_id:
                        # Create order tracking record
                        zerodha_order = ZerodhaOrder(
                            order_id=order_id,
                            symbol=order_request.symbol,
                            transaction_type=order_request.transaction_type.value,
                            quantity=order_request.quantity,
                            order_type=order_request.order_type.value,
                            product=order_request.product.value,
                            status="OPEN",
                            price=order_request.price,
                            trigger_price=order_request.trigger_price,
                            pending_quantity=order_request.quantity,
                            order_timestamp=datetime.now(),
                            tag=order_request.tag,
                            trade_id=order_request.trade_id
                        )
                        
                        # Store order tracking
                        self.active_orders[order_id] = zerodha_order
                        
                        if order_request.trade_id:
                            self.order_trade_mapping[order_id] = order_request.trade_id
                        
                        self.daily_order_count += 1
                        
                        monitor.add_context(
                            order_id=order_id,
                            symbol=order_request.symbol,
                            transaction_type=order_request.transaction_type.value,
                            quantity=order_request.quantity
                        )
                        
                        log_trading_event(
                            logger, "ORDER_PLACED_SUCCESS",
                            order_request.symbol, {
                                "order_id": order_id,
                                "transaction_type": order_request.transaction_type.value,
                                "quantity": order_request.quantity,
                                "order_type": order_request.order_type.value,
                                "trade_id": order_request.trade_id
                            }
                        )
                        
                        return OrderResponse(
                            order_id=order_id,
                            status="SUCCESS",
                            message="Order placed successfully"
                        )
                    else:
                        raise Exception("Order placement failed - no order ID returned")
        
        try:
            return await with_retry(_place_order_operation, ORDER_RETRY_CONFIG)
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.HIGH,
                "ZerodhaOrderManager", "place_order",
                {
                    "symbol": order_request.symbol,
                    "transaction_type": order_request.transaction_type.value,
                    "quantity": order_request.quantity
                }
            )
            
            return OrderResponse(
                order_id=None,
                status="ERROR",
                message="Order placement failed",
                error=str(e)
            )
    
    async def place_stop_loss_order(self, 
                                  symbol: str, 
                                  quantity: int, 
                                  trigger_price: float,
                                  transaction_type: KiteTransactionType,
                                  trade_id: Optional[str] = None) -> OrderResponse:
        """Place stop loss order"""
        
        order_request = OrderRequest(
            symbol=symbol,
            transaction_type=transaction_type,
            quantity=quantity,
            order_type=KiteOrderType.SL_M,  # Stop loss market order
            product=KiteProductType.MIS,
            trigger_price=trigger_price,
            tag=f"SL_{trade_id[:8] if trade_id else 'MANUAL'}",
            trade_id=trade_id
        )
        
        return await self.place_order(order_request)
    
    async def place_target_order(self, 
                               symbol: str, 
                               quantity: int, 
                               price: float,
                               transaction_type: KiteTransactionType,
                               trade_id: Optional[str] = None) -> OrderResponse:
        """Place target/limit order"""
        
        order_request = OrderRequest(
            symbol=symbol,
            transaction_type=transaction_type,
            quantity=quantity,
            order_type=KiteOrderType.LIMIT,
            product=KiteProductType.MIS,
            price=price,
            tag=f"TGT_{trade_id[:8] if trade_id else 'MANUAL'}",
            trade_id=trade_id
        )
        
        return await self.place_order(order_request)
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an active order"""
        try:
            async with self.order_rate_limiter:
                success = await self.zerodha_client.cancel_order(order_id)
                
                if success and order_id in self.active_orders:
                    order = self.active_orders[order_id]
                    order.status = "CANCELLED"
                    
                    # Move to completed orders
                    self.completed_orders[order_id] = order
                    del self.active_orders[order_id]
                    
                    log_trading_event(
                        logger, "ORDER_CANCELLED",
                        order.symbol, {
                            "order_id": order_id,
                            "trade_id": order.trade_id
                        }
                    )
                
                return success
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.MEDIUM,
                "ZerodhaOrderManager", "cancel_order",
                {"order_id": order_id}
            )
            return False
    
    async def cancel_orders_for_trade(self, trade_id: str) -> Dict[str, bool]:
        """Cancel all orders associated with a trade"""
        results = {}
        
        try:
            # Find orders for this trade
            trade_orders = [
                order_id for order_id, order in self.active_orders.items()
                if order.trade_id == trade_id
            ]
            
            # Cancel each order
            for order_id in trade_orders:
                success = await self.cancel_order(order_id)
                results[order_id] = success
            
            logger.info("Cancelled orders for trade", 
                       trade_id=trade_id, 
                       order_count=len(trade_orders),
                       results=results)
        
        except Exception as e:
            self.error_handler.handle_error(e, "cancel_orders_for_trade")
        
        return results
    
    async def sync_orders(self) -> Dict[str, Any]:
        """Synchronize order status with Zerodha"""
        try:
            with PerformanceMonitor(logger, "sync_orders") as monitor:
                # Get all orders from Zerodha
                zerodha_orders = await self.zerodha_client.get_orders()
                
                updated_orders = 0
                completed_orders = 0
                
                # Update our order tracking
                for zerodha_order_data in zerodha_orders:
                    order_id = zerodha_order_data.get("order_id")
                    
                    if order_id in self.active_orders:
                        order = self.active_orders[order_id]
                        
                        # Update order status
                        old_status = order.status
                        order.status = zerodha_order_data.get("status", "UNKNOWN")
                        order.filled_quantity = int(zerodha_order_data.get("filled_quantity", 0))
                        order.pending_quantity = int(zerodha_order_data.get("pending_quantity", 0))
                        order.average_price = float(zerodha_order_data.get("average_price", 0)) if zerodha_order_data.get("average_price") else None
                        
                        # Parse timestamps
                        if zerodha_order_data.get("exchange_timestamp"):
                            try:
                                order.exchange_timestamp = datetime.fromisoformat(
                                    zerodha_order_data["exchange_timestamp"].replace("Z", "+00:00")
                                )
                            except ValueError:
                                pass
                        
                        updated_orders += 1
                        
                        # Move completed orders
                        if order.status in ["COMPLETE", "CANCELLED", "REJECTED"]:
                            self.completed_orders[order_id] = order
                            del self.active_orders[order_id]
                            completed_orders += 1
                            
                            # Log order completion
                            if order.status == "COMPLETE":
                                log_trading_event(
                                    logger, "ORDER_COMPLETED",
                                    order.symbol, {
                                        "order_id": order_id,
                                        "filled_quantity": order.filled_quantity,
                                        "average_price": order.average_price,
                                        "trade_id": order.trade_id
                                    }
                                )
                
                self.last_order_sync = datetime.now()
                
                monitor.add_context(
                    total_orders=len(zerodha_orders),
                    updated_orders=updated_orders,
                    completed_orders=completed_orders,
                    active_orders=len(self.active_orders)
                )
                
                return {
                    "sync_timestamp": self.last_order_sync.isoformat(),
                    "total_zerodha_orders": len(zerodha_orders),
                    "updated_orders": updated_orders,
                    "completed_orders": completed_orders,
                    "active_orders": len(self.active_orders)
                }
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaOrderManager", "sync_orders"
            )
            return {}
    
    async def _validate_order_request(self, order_request: OrderRequest) -> Optional[str]:
        """Validate order request parameters"""
        try:
            # Check symbol
            if not order_request.symbol or order_request.symbol not in settings.nifty50_symbols_list:
                return f"Invalid symbol: {order_request.symbol}"
            
            # Check quantity
            if order_request.quantity <= 0:
                return f"Invalid quantity: {order_request.quantity}"
            
            # Check price for limit orders
            if order_request.order_type in [KiteOrderType.LIMIT, KiteOrderType.SL] and not order_request.price:
                return "Price required for limit/stop loss orders"
            
            # Check trigger price for stop loss orders
            if order_request.order_type in [KiteOrderType.SL, KiteOrderType.SL_M] and not order_request.trigger_price:
                return "Trigger price required for stop loss orders"
            
            # Check price values are positive
            if order_request.price and order_request.price <= 0:
                return f"Invalid price: {order_request.price}"
            
            if order_request.trigger_price and order_request.trigger_price <= 0:
                return f"Invalid trigger price: {order_request.trigger_price}"
            
            return None  # No validation errors
        
        except Exception as e:
            return f"Validation error: {str(e)}"
    
    async def _calculate_position_size(self, signal: TradingSignalSchema) -> int:
        """Calculate position size based on risk management rules"""
        try:
            # Use the default position size for now
            # This can be enhanced with percentage-based or volatility-based sizing
            base_amount = settings.trading.DEFAULT_POSITION_SIZE
            entry_price = signal.entry_price
            
            # Calculate quantity
            quantity = int(base_amount / entry_price)
            
            # Ensure minimum quantity
            return max(1, quantity)
        
        except Exception as e:
            self.error_handler.handle_error(e, "_calculate_position_size")
            return 1  # Fallback to minimum quantity
    
    def get_order_status(self, order_id: str) -> Optional[ZerodhaOrder]:
        """Get order status by order ID"""
        if order_id in self.active_orders:
            return self.active_orders[order_id]
        elif order_id in self.completed_orders:
            return self.completed_orders[order_id]
        return None
    
    def get_orders_for_trade(self, trade_id: str) -> List[ZerodhaOrder]:
        """Get all orders for a specific trade"""
        orders = []
        
        # Check active orders
        for order in self.active_orders.values():
            if order.trade_id == trade_id:
                orders.append(order)
        
        # Check completed orders
        for order in self.completed_orders.values():
            if order.trade_id == trade_id:
                orders.append(order)
        
        return orders
    
    def get_order_statistics(self) -> Dict[str, Any]:
        """Get order management statistics"""
        return {
            "active_orders": len(self.active_orders),
            "completed_orders": len(self.completed_orders),
            "daily_order_count": self.daily_order_count,
            "daily_order_limit": self.daily_order_limit,
            "last_sync": self.last_order_sync.isoformat() if self.last_order_sync else None,
            "order_trade_mappings": len(self.order_trade_mapping)
        }
    
    async def cleanup_old_orders(self, days: int = 7):
        """Clean up old completed orders"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days)
            
            orders_to_remove = []
            for order_id, order in self.completed_orders.items():
                if order.order_timestamp and order.order_timestamp < cutoff_date:
                    orders_to_remove.append(order_id)
            
            for order_id in orders_to_remove:
                del self.completed_orders[order_id]
                if order_id in self.order_trade_mapping:
                    del self.order_trade_mapping[order_id]
            
            logger.info("Cleaned up old orders", removed_count=len(orders_to_remove))
        
        except Exception as e:
            self.error_handler.handle_error(e, "cleanup_old_orders")

# Global Zerodha order manager (will be initialized with client)
zerodha_order_manager: Optional[ZerodhaOrderManager] = None

def initialize_zerodha_order_manager(zerodha_client: ZerodhaKiteClient) -> ZerodhaOrderManager:
    """Initialize global Zerodha order manager"""
    global zerodha_order_manager
    zerodha_order_manager = ZerodhaOrderManager(zerodha_client)
    return zerodha_order_manager

def get_zerodha_order_manager() -> Optional[ZerodhaOrderManager]:
    """Get the global Zerodha order manager"""
    return zerodha_order_manager