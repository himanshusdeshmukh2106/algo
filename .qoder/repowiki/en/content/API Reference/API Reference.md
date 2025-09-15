# API Reference

<cite>
**Referenced Files in This Document**   
- [control.py](file://app/api/endpoints/control.py)
- [strategies.py](file://app/api/endpoints/strategies.py)
- [system.py](file://app/api/endpoints/system.py)
- [trades.py](file://app/api/endpoints/trades.py)
- [zerodha.py](file://app/api/endpoints/zerodha.py)
- [schemas.py](file://app/models/schemas.py)
- [endpoints.py](file://app/websocket/endpoints.py)
- [manager.py](file://app/websocket/manager.py)
- [broadcaster.py](file://app/websocket/broadcaster.py)
- [routes.py](file://app/api/routes.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [RESTful API Endpoints](#restful-api-endpoints)
   - [Control Endpoints](#control-endpoints)
   - [Strategies Endpoints](#strategies-endpoints)
   - [System Endpoints](#system-endpoints)
   - [Trades Endpoints](#trades-endpoints)
   - [Zerodha Endpoints](#zerodha-endpoints)
3. [WebSocket Interface](#websocket-interface)
   - [Connection Process](#connection-process)
   - [Message Formats](#message-formats)
   - [Event Types](#event-types)
4. [Request/Response Schemas](#requestresponse-schemas)
5. [Authentication and Security](#authentication-and-security)
6. [Rate Limiting and Versioning](#rate-limiting-and-versioning)
7. [Client Implementation Examples](#client-implementation-examples)
8. [Error Handling](#error-handing)

## Introduction
The NIFTY 50 Trading System provides a comprehensive API for managing trading strategies, executing trades, monitoring system status, and integrating with the Zerodha brokerage platform. This API reference documents all RESTful endpoints and WebSocket interfaces exposed by the system. The API is built using FastAPI and follows REST principles with predictable resource-oriented URLs, proper HTTP response codes, and JSON responses.

The system is designed to support algorithmic trading strategies focused on consolidation breakout patterns in NIFTY 50 stocks. It includes sophisticated risk management, real-time market data processing, and WebSocket-based real-time updates for trading signals, price movements, and system events.

**Section sources**
- [routes.py](file://app/api/routes.py#L1-L53)

## RESTful API Endpoints

### Control Endpoints
The control endpoints provide functionality for manual trade execution, simulation, and system control operations.

```mermaid
flowchart TD
A["POST /control/execute-signal"] --> B["Execute trading signal"]
A --> C["Validate signal data"]
A --> D["Validate risk"]
A --> E["Execute trade"]
A --> F["Return trade details"]
G["POST /control/simulate-signal"] --> H["Simulate trading signal"]
G --> I["Validate signal data"]
G --> J["Validate risk"]
G --> K["Calculate position size"]
G --> L["Return simulation results"]
M["POST /control/close-all-positions"] --> N["Close all active positions"]
M --> O["Get active positions"]
M --> P["Close each position"]
M --> Q["Return closure results"]
```

**Diagram sources**
- [control.py](file://app/api/endpoints/control.py#L1-L400)

**Section sources**
- [control.py](file://app/api/endpoints/control.py#L1-L400)

### Strategies Endpoints
The strategies endpoints manage strategy execution, signal monitoring, and consolidation box tracking.

```mermaid
flowchart TD
A["POST /strategies/start"] --> B["Start strategy execution"]
A --> C["Initialize strategy manager"]
A --> D["Begin pattern detection"]
A --> E["Start signal generation"]
F["POST /strategies/stop"] --> G["Stop strategy execution"]
F --> H["Stop pattern detection"]
F --> I["Stop signal generation"]
J["GET /strategies/signals"] --> K["Get recent trading signals"]
J --> L["Retrieve signals from manager"]
J --> M["Format signal data"]
J --> N["Return signal list"]
O["GET /strategies/reversal-monitoring"] --> P["Get reversal monitoring status"]
O --> Q["Retrieve monitoring data"]
O --> R["Format monitoring information"]
O --> S["Return monitoring status"]
```

**Diagram sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L1-L413)

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L1-L413)

### System Endpoints
The system endpoints provide system status, configuration, performance metrics, and maintenance operations.

```mermaid
flowchart TD
A["GET /system/status"] --> B["Get system status"]
A --> C["Check component statuses"]
A --> D["Determine overall status"]
A --> E["Return status information"]
F["POST /system/trading/start"] --> G["Start trading system"]
F --> H["Start position monitoring"]
F --> I["Start risk monitoring"]
F --> J["Log system event"]
K["POST /system/trading/stop"] --> L["Stop trading system"]
K --> M["Stop position monitoring"]
K --> N["Stop risk monitoring"]
O["POST /system/trading/emergency-stop"] --> P["Activate emergency stop"]
O --> Q["Close all positions"]
O --> R["Stop all monitoring"]
O --> S["Log emergency event"]
T["GET /system/logs"] --> U["Get system logs"]
T --> V["Query database for events"]
T --> W["Format log entries"]
T --> X["Return logs"]
```

**Diagram sources**
- [system.py](file://app/api/endpoints/system.py#L1-L466)

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L1-L466)

### Trades Endpoints
The trades endpoints manage trade execution, position monitoring, and trade history.

```mermaid
flowchart TD
A["GET /trades/active"] --> B["Get active trades"]
A --> C["Retrieve active positions"]
A --> D["Fetch market data"]
A --> E["Calculate PnL"]
A --> F["Return trade details"]
G["GET /trades/history"] --> H["Get trade history"]
G --> I["Query database for trades"]
G --> J["Format trade data"]
G --> K["Return trade list"]
L["POST /trades/execute"] --> M["Execute manual trade"]
L --> N["Validate trade request"]
L --> O["Validate risk"]
L --> P["Execute signal"]
L --> Q["Return execution results"]
R["POST /trades/{trade_id}/close"] --> S["Close specific trade"]
R --> T["Validate trade ID"]
R --> U["Check if active"]
R --> V["Close position"]
R --> W["Return closure status"]
```

**Diagram sources**
- [trades.py](file://app/api/endpoints/trades.py#L1-L456)

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L1-L456)

### Zerodha Endpoints
The Zerodha endpoints manage integration with the Zerodha brokerage platform, including authentication, order management, and market data.

```mermaid
flowchart TD
A["GET /zerodha/status"] --> B["Get integration status"]
A --> C["Retrieve status information"]
A --> D["Return status details"]
E["POST /zerodha/initialize"] --> F["Initialize integration"]
E --> G["Validate settings"]
E --> H["Initialize Zerodha services"]
E --> I["Return initialization status"]
J["GET /zerodha/market-data/nifty50"] --> K["Get NIFTY 50 real-time data"]
J --> L["Fetch data from Zerodha"]
J --> M["Return market data"]
N["GET /zerodha/instruments"] --> O["Get available instruments"]
N --> P["Retrieve instruments from Zerodha"]
N --> Q["Format instrument data"]
N --> R["Return instruments list"]
S["GET /zerodha/positions"] --> T["Get current positions"]
S --> U["Retrieve positions from Zerodha"]
S --> V["Return positions data"]
W["POST /zerodha/callback"] --> X["Handle OAuth callback"]
W --> Y["Generate access token"]
W --> Z["Update credentials"]
W --> AA["Initialize integration"]
```

**Diagram sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L1-L777)

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L1-L777)

## WebSocket Interface

### Connection Process
The WebSocket interface provides real-time communication between the server and clients for immediate updates on trading signals, price movements, and system events.

```mermaid
sequenceDiagram
participant Client
participant Server
Client->>Server : Connect to /ws
Server->>Client : Accept connection
Server->>Client : Send connection status
Client->>Server : Send subscription messages
Server->>Client : Confirm subscriptions
loop Broadcast Loop
Server->>Client : Send real-time updates
end
Client->>Server : Send heartbeat
Server->>Client : Send heartbeat response
Client->>Server : Disconnect
Server->>Client : Clean up connection
```

**Diagram sources**
- [endpoints.py](file://app/websocket/endpoints.py#L1-L80)
- [manager.py](file://app/websocket/manager.py#L1-L442)

**Section sources**
- [endpoints.py](file://app/websocket/endpoints.py#L1-L80)
- [manager.py](file://app/websocket/manager.py#L1-L442)

### Message Formats
WebSocket messages follow a standardized format with type, timestamp, and data fields.

```mermaid
classDiagram
class WebSocketMessage {
+type : str
+timestamp : datetime
+data : Dict[str, Any]
}
class PriceUpdateMessage {
+type : str = "price_update"
+symbol : str
+price : float
+volume : int
+change_percent : float
}
class SignalMessage {
+type : str = "signal"
+signal : TradingSignalSchema
}
class TradeUpdateMessage {
+type : str = "trade_update"
+trade : TradeSchema
}
class SystemEventMessage {
+type : str = "system_event"
+event : SystemEventSchema
}
WebSocketMessage <|-- PriceUpdateMessage
WebSocketMessage <|-- SignalMessage
WebSocketMessage <|-- TradeUpdateMessage
WebSocketMessage <|-- SystemEventMessage
```

**Diagram sources**
- [schemas.py](file://app/models/schemas.py#L1-L492)
- [broadcaster.py](file://app/websocket/broadcaster.py#L1-L432)

### Event Types
The system broadcasts various event types to subscribed clients.

```mermaid
flowchart TD
A["WebSocket Event Types"] --> B["PRICE_UPDATE"]
A --> C["SIGNAL_ALERT"]
A --> D["TRADE_UPDATE"]
A --> E["PATTERN_UPDATE"]
A --> F["SYSTEM_STATUS"]
A --> G["ERROR"]
A --> H["HEARTBEAT"]
A --> I["SUBSCRIPTION_CONFIRM"]
A --> J["CONNECTION_STATUS"]
B --> K["Real-time price movements"]
C --> L["New trading signals"]
D --> M["Trade execution and updates"]
E --> N["Pattern detection updates"]
F --> O["System health and status"]
G --> P["Error notifications"]
H --> Q["Connection health"]
I --> R["Subscription changes"]
J --> S["Connection lifecycle"]
```

**Diagram sources**
- [manager.py](file://app/websocket/manager.py#L1-L442)
- [broadcaster.py](file://app/websocket/broadcaster.py#L1-L432)

## Request/Response Schemas
The API uses Pydantic models for request and response validation.

```mermaid
classDiagram
class SignalType {
BREAKOUT_LONG
BREAKOUT_SHORT
REVERSAL_LONG
REVERSAL_SHORT
}
class TradeType {
BUY
SELL
}
class SignalStrength {
LOW
MEDIUM
HIGH
}
class TradeStatus {
OPEN
CLOSED
CANCELLED
}
class ExitReason {
TARGET_HIT
STOP_LOSS
BREAKEVEN
MARKET_CLOSE
MANUAL_CLOSE
}
class CandleDataSchema {
+symbol : str
+timestamp : datetime
+open : float
+high : float
+low : float
+close : float
+volume : int
}
class ConsolidationBoxSchema {
+id : Optional[int]
+symbol : str
+start_time : datetime
+end_time : datetime
+high : float
+low : float
+is_active : bool
+candle_count : int
+avg_body_size_percent : Optional[float]
}
class TradingSignalSchema {
+id : Optional[int]
+symbol : str
+signal_type : SignalType
+timestamp : datetime
+entry_price : float
+stop_loss : float
+target : float
+adx_value : float
+consolidation_box_id : Optional[int]
+is_executed : bool
+trade_id : Optional[uuid.UUID]
}
class TradeSchema {
+id : Optional[uuid.UUID]
+symbol : str
+trade_type : SignalType
+entry_price : float
+entry_time : datetime
+stop_loss : float
+target : float
+quantity : int
+status : TradeStatus
+exit_price : Optional[float]
+exit_time : Optional[datetime]
+pnl : Optional[float]
+exit_reason : Optional[ExitReason]
+consolidation_box_id : Optional[int]
+adx_value : Optional[float]
+breakeven_moved : bool
}
class TradeCreateRequest {
+symbol : str
+trade_type : SignalType
+entry_price : float
+stop_loss : float
+target : float
+quantity : int
+consolidation_box_id : Optional[int]
+adx_value : Optional[float]
}
class TradeUpdateRequest {
+exit_price : Optional[float]
+exit_reason : Optional[ExitReason]
+status : Optional[TradeStatus]
+stop_loss : Optional[float]
+target : Optional[float]
+breakeven_moved : Optional[bool]
}
SignalType --> TradingSignalSchema
TradeType --> TradeSchema
SignalStrength --> TradingSignalSchema
TradeStatus --> TradeSchema
ExitReason --> TradeSchema
CandleDataSchema --> ConsolidationBoxSchema
ConsolidationBoxSchema --> TradingSignalSchema
TradingSignalSchema --> TradeSchema
TradeCreateRequest --> TradeSchema
TradeUpdateRequest --> TradeSchema
```

**Diagram sources**
- [schemas.py](file://app/models/schemas.py#L1-L492)

**Section sources**
- [schemas.py](file://app/models/schemas.py#L1-L492)

## Authentication and Security
The API uses API key-based authentication for secure access to endpoints. API keys are managed through environment variables and should be stored securely.

For Zerodha integration, OAuth 2.0 is used for authentication. The system provides endpoints for generating login URLs and handling OAuth callbacks to securely obtain access tokens without exposing credentials.

Input validation is performed using Pydantic models with field constraints and custom validators to ensure data integrity and prevent injection attacks. Sensitive operations require explicit confirmation and are logged for audit purposes.

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L1-L777)
- [schemas.py](file://app/models/schemas.py#L1-L492)

## Rate Limiting and Versioning
The API implements rate limiting to prevent abuse and ensure system stability. Rate limits are configured in the system settings and applied at the endpoint level.

The API follows a versioning strategy with the base URL including the version number (e.g., /api/v1/). This allows for backward compatibility when introducing new features or making breaking changes. Deprecated endpoints are maintained for a reasonable period with appropriate deprecation headers.

Backward compatibility is maintained by preserving existing request/response schemas when possible and providing migration guides for breaking changes. The system logs API usage patterns to inform future compatibility decisions.

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L1-L777)
- [system.py](file://app/api/endpoints/system.py#L1-L466)

## Client Implementation Examples

### Python Client Example
```python
import requests
import json

# Base API configuration
BASE_URL = "http://localhost:8000/api/v1"
API_KEY = "your_api_key_here"

# Headers for authentication
headers = {
    "Content-Type": "application/json",
    "X-API-Key": API_KEY
}

# Start strategy execution
def start_strategy():
    response = requests.post(f"{BASE_URL}/strategies/start", headers=headers)
    return response.json()

# Get recent trading signals
def get_recent_signals():
    response = requests.get(f"{BASE_URL}/strategies/signals?limit=10", headers=headers)
    return response.json()

# Execute a manual trade
def execute_trade(symbol, entry_price, stop_loss, target, quantity):
    trade_data = {
        "symbol": symbol,
        "trade_type": "BREAKOUT_LONG",
        "entry_price": entry_price,
        "stop_loss": stop_loss,
        "target": target,
        "quantity": quantity
    }
    response = requests.post(f"{BASE_URL}/trades/execute", 
                           json=trade_data, headers=headers)
    return response.json()

# Get system status
def get_system_status():
    response = requests.get(f"{BASE_URL}/system/status", headers=headers)
    return response.json()

# WebSocket connection
import asyncio
import websockets

async def websocket_listener():
    uri = "ws://localhost:8000/ws"
    async with websockets.connect(uri) as websocket:
        # Subscribe to signal alerts
        await websocket.send(json.dumps({
            "type": "subscribe",
            "subscription": "signals"
        }))
        
        # Listen for messages
        while True:
            message = await websocket.recv()
            data = json.loads(message)
            if data["type"] == "signal_alert":
                print(f"New signal: {data['signal']['symbol']} - {data['signal']['signal_type']}")
```

### JavaScript Client Example
```javascript
// Base API configuration
const BASE_URL = 'http://localhost:8000/api/v1';
const API_KEY = 'your_api_key_here';

// Headers for authentication
const headers = {
    'Content-Type': 'application/json',
    'X-API-Key': API_KEY
};

// Start strategy execution
async function startStrategy() {
    const response = await fetch(`${BASE_URL}/strategies/start`, {
        method: 'POST',
        headers: headers
    });
    return await response.json();
}

// Get recent trading signals
async function getRecentSignals(limit = 10) {
    const response = await fetch(`${BASE_URL}/strategies/signals?limit=${limit}`, {
        method: 'GET',
        headers: headers
    });
    return await response.json();
}

// Execute a manual trade
async function executeTrade(symbol, entryPrice, stopLoss, target, quantity) {
    const tradeData = {
        symbol: symbol,
        trade_type: 'BREAKOUT_LONG',
        entry_price: entryPrice,
        stop_loss: stopLoss,
        target: target,
        quantity: quantity
    };
    
    const response = await fetch(`${BASE_URL}/trades/execute`, {
        method: 'POST',
        headers: headers,
        body: JSON.stringify(tradeData)
    });
    return await response.json();
}

// Get system status
async function getSystemStatus() {
    const response = await fetch(`${BASE_URL}/system/status`, {
        method: 'GET',
        headers: headers
    });
    return await response.json();
}

// WebSocket connection
function setupWebSocket() {
    const ws = new WebSocket('ws://localhost:8000/ws');
    
    ws.onopen = () => {
        console.log('WebSocket connected');
        
        // Subscribe to signal alerts
        ws.send(JSON.stringify({
            type: 'subscribe',
            subscription: 'signals'
        }));
    };
    
    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        
        if (data.type === 'signal_alert') {
            console.log(`New signal: ${data.signal.symbol} - ${data.signal.signal_type}`);
        }
    };
    
    ws.onclose = () => {
        console.log('WebSocket disconnected');
    };
    
    return ws;
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L1-L413)
- [trades.py](file://app/api/endpoints/trades.py#L1-L456)
- [system.py](file://app/api/endpoints/system.py#L1-L466)
- [endpoints.py](file://app/websocket/endpoints.py#L1-L80)

## Error Handling
The API follows standard HTTP status codes for error reporting. Common error codes include:

- 400 Bad Request: Invalid request parameters or missing required fields
- 401 Unauthorized: Authentication failed or missing credentials
- 403 Forbidden: Insufficient permissions for the requested operation
- 404 Not Found: Requested resource does not exist
- 429 Too Many Requests: Rate limit exceeded
- 500 Internal Server Error: Server-side error occurred
- 503 Service Unavailable: Service is temporarily unavailable

Error responses include a JSON body with error details:

```json
{
  "detail": "Error description"
}
```

For complex validation errors, the response may include additional details:

```json
{
  "detail": {
    "message": "Trade validation failed",
    "reasons": ["Insufficient risk tolerance", "Position concentration limit exceeded"],
    "recommended_quantity": 5
  }
}
```

The system logs all errors with appropriate severity levels and context for debugging and monitoring purposes.

**Section sources**
- [control.py](file://app/api/endpoints/control.py#L1-L400)
- [strategies.py](file://app/api/endpoints/strategies.py#L1-L413)
- [system.py](file://app/api/endpoints/system.py#L1-L466)
- [trades.py](file://app/api/endpoints/trades.py#L1-L456)
- [zerodha.py](file://app/api/endpoints/zerodha.py#L1-L777)