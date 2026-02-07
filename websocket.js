/**
 * WebSocket Service
 *
 * Manages the WebSocket connection lifecycle with features essential
 * for production-quality real-time applications.
 *
 * Concepts:
 *
 * 1. Singleton Pattern:
 *    Single WebSocket connection shared across the entire app.
 *    Multiple React components can subscribe to different event types.
 *
 * 2. Auto-Reconnect with Exponential Backoff:
 *    If the connection drops (network glitch, server restart), we
 *    automatically attempt to reconnect with increasing delays:
 *    1s → 2s → 4s → 8s → 16s → 30s (capped)
 *    This prevents hammering the server during outages.
 *
 * 3. Heartbeat Mechanism:
 *    Client sends a "heartbeat" every 30 seconds to:
 *    - Keep the connection alive (prevent proxy/firewall timeout)
 *    - Refresh the user's "online" status in Redis
 *
 * 4. Event Emitter Pattern:
 *    Components register callbacks for specific event types:
 *    ws.on("new_message", handleMessage)
 *    ws.on("typing", handleTyping)
 *    When a message arrives, only the relevant callbacks fire.
 */

class WebSocketService {
  constructor() {
    this.ws = null;
    this.listeners = {};       // eventType → Set of callbacks
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 10;
    this.heartbeatInterval = null;
    this.reconnectTimeout = null;
    this.isIntentionalClose = false;
  }

  /**
   * Establish WebSocket connection.
   * @param {string} token - JWT token for authentication
   */
  connect(token) {
    if (this.ws?.readyState === WebSocket.OPEN) return;

    this.isIntentionalClose = false;
    const wsUrl = `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}/ws?token=${token}`;

    this.ws = new WebSocket(wsUrl);

    // ─── Connection Opened ────────────────────────────────
    this.ws.onopen = () => {
      console.log("✅ WebSocket connected");
      this.reconnectAttempts = 0;
      this.startHeartbeat();
      this.emit("connection", { status: "connected" });
    };

    // ─── Message Received ─────────────────────────────────
    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        this.emit(data.type, data);
      } catch (err) {
        console.error("Failed to parse WebSocket message:", err);
      }
    };

    // ─── Connection Closed ────────────────────────────────
    this.ws.onclose = (event) => {
      console.log(`🔌 WebSocket closed (code: ${event.code})`);
      this.stopHeartbeat();
      this.emit("connection", { status: "disconnected" });

      if (!this.isIntentionalClose && event.code !== 4001) {
        this.attemptReconnect(token);
      }
    };

    // ─── Connection Error ─────────────────────────────────
    this.ws.onerror = (error) => {
      console.error("❌ WebSocket error:", error);
      this.emit("connection", { status: "error" });
    };
  }

  /**
   * Reconnect with exponential backoff.
   * Delay doubles each attempt: 1s, 2s, 4s, 8s... up to 30s max.
   */
  attemptReconnect(token) {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.log("Max reconnect attempts reached");
      this.emit("connection", { status: "failed" });
      return;
    }

    const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 30000);
    console.log(`Reconnecting in ${delay / 1000}s (attempt ${this.reconnectAttempts + 1})`);

    this.emit("connection", { status: "reconnecting", attempt: this.reconnectAttempts + 1 });

    this.reconnectTimeout = setTimeout(() => {
      this.reconnectAttempts++;
      this.connect(token);
    }, delay);
  }

  /**
   * Send a heartbeat every 30 seconds to maintain presence.
   */
  startHeartbeat() {
    this.stopHeartbeat();
    this.heartbeatInterval = setInterval(() => {
      this.send("heartbeat", {});
    }, 30000);
  }

  stopHeartbeat() {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
      this.heartbeatInterval = null;
    }
  }

  /**
   * Send a message through the WebSocket.
   * @param {string} type - Message type (e.g., "chat_message", "typing")
   * @param {object} payload - Message data
   */
  send(type, payload) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type, payload }));
    }
  }

  /**
   * Register a callback for a specific event type.
   * Returns an unsubscribe function for cleanup.
   */
  on(eventType, callback) {
    if (!this.listeners[eventType]) {
      this.listeners[eventType] = new Set();
    }
    this.listeners[eventType].add(callback);

    // Return cleanup function (used in useEffect return)
    return () => this.listeners[eventType]?.delete(callback);
  }

  /**
   * Emit an event to all registered listeners.
   */
  emit(eventType, data) {
    this.listeners[eventType]?.forEach((callback) => {
      try {
        callback(data);
      } catch (err) {
        console.error(`Error in ${eventType} listener:`, err);
      }
    });
  }

  /**
   * Gracefully close the connection.
   */
  disconnect() {
    this.isIntentionalClose = true;
    this.stopHeartbeat();
    if (this.reconnectTimeout) clearTimeout(this.reconnectTimeout);
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}

// Singleton export
const wsService = new WebSocketService();
export default wsService;
