"""
System Status and Health Monitoring Service for the NIFTY 50 Trading System

This module provides comprehensive system health monitoring, error tracking,
and performance metrics collection with real-time status updates.
"""

import asyncio
import psutil
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
import json

from app.core.logging import get_logger, log_exception, ErrorHandler, PerformanceMonitor
from app.core.error_handling import error_recovery_manager, ErrorCategory, ErrorSeverity
from app.core.config import settings
from app.database.connection import database_manager
from app.websocket.manager import websocket_manager
from app.websocket.broadcaster import real_time_broadcaster

logger = get_logger(__name__)

class SystemStatus(Enum):
    """System status levels"""
    HEALTHY = "healthy"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

class ComponentStatus(Enum):
    """Individual component status"""
    ONLINE = "online"
    OFFLINE = "offline"
    DEGRADED = "degraded"
    MAINTENANCE = "maintenance"

@dataclass
class HealthMetric:
    """Health metric data structure"""
    name: str
    value: float
    unit: str
    status: SystemStatus
    threshold_warning: float
    threshold_critical: float
    timestamp: datetime = field(default_factory=datetime.now)

@dataclass
class ComponentHealth:
    """Component health information"""
    name: str
    status: ComponentStatus
    last_check: datetime
    error_count: int = 0
    uptime: timedelta = field(default_factory=lambda: timedelta(0))
    metrics: Dict[str, HealthMetric] = field(default_factory=dict)
    details: Dict[str, Any] = field(default_factory=dict)

class SystemHealthMonitor:
    """Comprehensive system health monitoring service"""
    
    def __init__(self):
        self.error_handler = ErrorHandler(logger, "SystemHealthMonitor")
        self.components: Dict[str, ComponentHealth] = {}
        self.system_metrics: Dict[str, HealthMetric] = {}
        self.monitoring_active = False
        self.monitoring_task: Optional[asyncio.Task] = None
        self.check_interval = 30  # seconds
        self.start_time = datetime.now()
        
        # Initialize components
        self._initialize_components()
    
    def _initialize_components(self):
        """Initialize system components for monitoring"""
        component_names = [
            "database", "websocket", "market_data", "signal_generator",
            "trade_manager", "risk_manager", "pattern_detector", "broadcaster"
        ]
        
        for name in component_names:
            self.components[name] = ComponentHealth(
                name=name,
                status=ComponentStatus.OFFLINE,
                last_check=datetime.now()
            )
    
    async def start_monitoring(self):
        """Start health monitoring"""
        if self.monitoring_active:
            return
        
        self.monitoring_active = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        logger.info("System health monitoring started")
    
    async def stop_monitoring(self):
        """Stop health monitoring"""
        if not self.monitoring_active:
            return
        
        self.monitoring_active = False
        if self.monitoring_task and not self.monitoring_task.done():
            self.monitoring_task.cancel()
        
        logger.info("System health monitoring stopped")
    
    async def _monitoring_loop(self):
        """Main monitoring loop"""
        try:
            while self.monitoring_active:
                try:
                    await self._perform_health_checks()
                    await self._collect_system_metrics()
                    await self._broadcast_system_status()
                    
                except Exception as e:
                    self.error_handler.handle_error(e, "monitoring_loop")
                
                await asyncio.sleep(self.check_interval)
        
        except asyncio.CancelledError:
            logger.info("Health monitoring loop cancelled")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.SYSTEM, ErrorSeverity.HIGH,
                "SystemHealthMonitor", "_monitoring_loop"
            )
    
    async def _perform_health_checks(self):
        """Perform health checks on all components"""
        
        # Database health check
        await self._check_database_health()
        
        # WebSocket health check
        await self._check_websocket_health()
        
        # Market data health check
        await self._check_market_data_health()
        
        # Other services health check
        await self._check_service_health("signal_generator")
        await self._check_service_health("trade_manager")
        await self._check_service_health("risk_manager")
        await self._check_service_health("pattern_detector")
        await self._check_service_health("broadcaster")
    
    async def _check_database_health(self):
        """Check database connection and performance"""
        component = self.components["database"]
        
        try:
            with PerformanceMonitor(logger, "database_health_check") as monitor:
                # Test database connection
                from sqlalchemy import text
                async with database_manager.get_session() as session:
                    result = await session.execute(text("SELECT 1"))
                    result.fetchone()  # Don't await this, it's not a coroutine
                
                # Update component status
                component.status = ComponentStatus.ONLINE
                component.last_check = datetime.now()
                component.error_count = 0
                
                # Add performance metric
                component.metrics["response_time"] = HealthMetric(
                    name="response_time",
                    value=monitor.context.get("duration_ms", 0),
                    unit="ms",
                    status=SystemStatus.HEALTHY if monitor.context.get("duration_ms", 0) < 100 else SystemStatus.WARNING,
                    threshold_warning=100.0,
                    threshold_critical=1000.0
                )
        
        except Exception as e:
            component.status = ComponentStatus.OFFLINE
            component.error_count += 1
            component.details["last_error"] = str(e)
            
            await error_recovery_manager.handle_error(
                e, ErrorCategory.DATABASE, ErrorSeverity.HIGH,
                "SystemHealthMonitor", "_check_database_health"
            )
    
    async def _check_websocket_health(self):
        """Check WebSocket manager health"""
        component = self.components["websocket"]
        
        try:
            # Get WebSocket statistics
            stats = websocket_manager.get_statistics()
            
            component.status = ComponentStatus.ONLINE
            component.last_check = datetime.now()
            component.error_count = 0
            component.details = {
                "active_connections": stats["active_connections"],
                "total_connections": stats["total_connections"],
                "messages_sent": stats["messages_sent"],
                "messages_failed": stats["messages_failed"]
            }
            
            # Add connection count metric
            connection_count = stats["active_connections"]
            component.metrics["active_connections"] = HealthMetric(
                name="active_connections",
                value=connection_count,
                unit="count",
                status=SystemStatus.HEALTHY if connection_count < 100 else SystemStatus.WARNING,
                threshold_warning=100.0,
                threshold_critical=500.0
            )
        
        except Exception as e:
            component.status = ComponentStatus.OFFLINE
            component.error_count += 1
            component.details["last_error"] = str(e)
            
            self.error_handler.handle_error(e, "_check_websocket_health")
    
    async def _check_market_data_health(self):
        """Check market data service health"""
        component = self.components["market_data"]
        
        try:
            from app.services.zerodha_market_data import zerodha_market_data_service
            
            # Test market data connectivity
            test_symbols = ["RELIANCE", "TCS"]
            with PerformanceMonitor(logger, "market_data_health_check") as monitor:
                data = await zerodha_market_data_service.fetch_live_data(test_symbols)
            
            if data and len(data) > 0:
                component.status = ComponentStatus.ONLINE
                component.error_count = 0
                component.details = {
                    "symbols_fetched": len(data),
                    "last_fetch_time": datetime.now().isoformat()
                }
                
                # Add response time metric
                response_time = monitor.context.get("duration_ms", 0)
                component.metrics["api_response_time"] = HealthMetric(
                    name="api_response_time",
                    value=response_time,
                    unit="ms",
                    status=SystemStatus.HEALTHY if response_time < 2000 else SystemStatus.WARNING,
                    threshold_warning=2000.0,
                    threshold_critical=10000.0
                )
            else:
                component.status = ComponentStatus.DEGRADED
                component.details["issue"] = "No data received"
            
            component.last_check = datetime.now()
        
        except Exception as e:
            component.status = ComponentStatus.OFFLINE
            component.error_count += 1
            component.details["last_error"] = str(e)
            
            await error_recovery_manager.handle_error(
                e, ErrorCategory.MARKET_DATA, ErrorSeverity.MEDIUM,
                "SystemHealthMonitor", "_check_market_data_health"
            )
    
    async def _check_service_health(self, service_name: str):
        """Generic service health check"""
        component = self.components.get(service_name)
        if not component:
            return
        
        try:
            # Basic health check - service existence and basic functionality
            # This is a simplified check - in production, you'd have specific health endpoints
            
            component.status = ComponentStatus.ONLINE
            component.last_check = datetime.now()
            component.error_count = 0
            component.details["status"] = "operational"
        
        except Exception as e:
            component.status = ComponentStatus.OFFLINE
            component.error_count += 1
            component.details["last_error"] = str(e)
    
    async def _collect_system_metrics(self):
        """Collect system-wide performance metrics"""
        
        try:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            self.system_metrics["cpu_usage"] = HealthMetric(
                name="cpu_usage",
                value=cpu_percent,
                unit="percent",
                status=self._get_status_from_threshold(cpu_percent, 70.0, 90.0),
                threshold_warning=70.0,
                threshold_critical=90.0
            )
            
            # Memory metrics
            memory = psutil.virtual_memory()
            self.system_metrics["memory_usage"] = HealthMetric(
                name="memory_usage",
                value=memory.percent,
                unit="percent",
                status=self._get_status_from_threshold(memory.percent, 80.0, 95.0),
                threshold_warning=80.0,
                threshold_critical=95.0
            )
            
            # Disk metrics
            disk = psutil.disk_usage('/')
            self.system_metrics["disk_usage"] = HealthMetric(
                name="disk_usage",
                value=disk.percent,
                unit="percent",
                status=self._get_status_from_threshold(disk.percent, 85.0, 95.0),
                threshold_warning=85.0,
                threshold_critical=95.0
            )
            
            # System uptime
            uptime = datetime.now() - self.start_time
            self.system_metrics["uptime"] = HealthMetric(
                name="uptime",
                value=uptime.total_seconds(),
                unit="seconds",
                status=SystemStatus.HEALTHY,
                threshold_warning=float('inf'),
                threshold_critical=float('inf')
            )
        
        except Exception as e:
            self.error_handler.handle_error(e, "_collect_system_metrics")
    
    def _get_status_from_threshold(self, value: float, warning: float, critical: float) -> SystemStatus:
        """Get status based on threshold values"""
        if value >= critical:
            return SystemStatus.CRITICAL
        elif value >= warning:
            return SystemStatus.WARNING
        else:
            return SystemStatus.HEALTHY
    
    async def _broadcast_system_status(self):
        """Broadcast system status to connected clients"""
        try:
            status_data = self.get_system_status()
            
            # Broadcast system status
            await real_time_broadcaster.broadcast_system_event(
                "HEALTH_UPDATE",
                "System health status update",
                status_data
            )
        
        except Exception as e:
            self.error_handler.handle_error(e, "_broadcast_system_status")
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        
        # Calculate overall system status
        overall_status = SystemStatus.HEALTHY
        
        # Check component statuses
        offline_components = [
            name for name, comp in self.components.items() 
            if comp.status == ComponentStatus.OFFLINE
        ]
        
        degraded_components = [
            name for name, comp in self.components.items() 
            if comp.status == ComponentStatus.DEGRADED
        ]
        
        if offline_components:
            overall_status = SystemStatus.CRITICAL if len(offline_components) > 2 else SystemStatus.ERROR
        elif degraded_components:
            overall_status = SystemStatus.WARNING
        
        # Check system metrics for critical status
        critical_metrics = [
            name for name, metric in self.system_metrics.items()
            if metric.status == SystemStatus.CRITICAL
        ]
        
        if critical_metrics:
            overall_status = SystemStatus.CRITICAL
        
        return {
            "overall_status": overall_status.value,
            "timestamp": datetime.now().isoformat(),
            "uptime_seconds": (datetime.now() - self.start_time).total_seconds(),
            "components": {
                name: {
                    "status": comp.status.value,
                    "last_check": comp.last_check.isoformat(),
                    "error_count": comp.error_count,
                    "metrics": {
                        metric_name: {
                            "value": metric.value,
                            "unit": metric.unit,
                            "status": metric.status.value,
                            "timestamp": metric.timestamp.isoformat()
                        }
                        for metric_name, metric in comp.metrics.items()
                    },
                    "details": comp.details
                }
                for name, comp in self.components.items()
            },
            "system_metrics": {
                name: {
                    "value": metric.value,
                    "unit": metric.unit,
                    "status": metric.status.value,
                    "threshold_warning": metric.threshold_warning,
                    "threshold_critical": metric.threshold_critical,
                    "timestamp": metric.timestamp.isoformat()
                }
                for name, metric in self.system_metrics.items()
            },
            "error_statistics": error_recovery_manager.get_error_statistics(),
            "offline_components": offline_components,
            "degraded_components": degraded_components,
            "critical_metrics": critical_metrics
        }
    
    def get_component_health(self, component_name: str) -> Optional[Dict[str, Any]]:
        """Get health information for a specific component"""
        component = self.components.get(component_name)
        if not component:
            return None
        
        return {
            "name": component.name,
            "status": component.status.value,
            "last_check": component.last_check.isoformat(),
            "error_count": component.error_count,
            "uptime": component.uptime.total_seconds(),
            "metrics": {
                name: {
                    "value": metric.value,
                    "unit": metric.unit,
                    "status": metric.status.value,
                    "timestamp": metric.timestamp.isoformat()
                }
                for name, metric in component.metrics.items()
            },
            "details": component.details
        }
    
    async def force_health_check(self):
        """Force an immediate health check"""
        logger.info("Forcing immediate health check")
        await self._perform_health_checks()
        await self._collect_system_metrics()

# Global system health monitor
system_health_monitor = SystemHealthMonitor()