import { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Line } from 'react-chartjs-2';
import { Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend } from 'chart.js';
import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import { Slider } from '@/components/ui/slider';
import { toast } from 'sonner';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend);

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export default function Dashboard({ user, onLogout }) {
  const [sensorData, setSensorData] = useState({
    gas_level: 0,
    rain_detected: false,
    temperature: 0,
    humidity: 0
  });
  const [deviceStatus, setDeviceStatus] = useState({
    led_status: false,
    fan_status: false,
    fan_speed: 0
  });
  const [alerts, setAlerts] = useState([]);
  const [logs, setLogs] = useState([]);
  const [weather, setWeather] = useState(null);
  const [sensorHistory, setSensorHistory] = useState([]);
  const [showGasAlert, setShowGasAlert] = useState(false);
  const [showRainAlert, setShowRainAlert] = useState(false);
  const wsRef = useRef(null);
  const audioRef = useRef(null);

  const getAuthHeaders = () => ({
    headers: { Authorization: `Bearer ${localStorage.getItem('token')}` }
  });

  useEffect(() => {
    fetchInitialData();
    connectWebSocket();
    const interval = setInterval(fetchWeather, 30000);
    return () => {
      clearInterval(interval);
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  const connectWebSocket = () => {
    const wsUrl = BACKEND_URL.replace('https://', 'wss://').replace('http://', 'ws://');
    const ws = new WebSocket(`${wsUrl}/ws`);
    
    ws.onopen = () => {
      console.log('WebSocket connected');
    };
    
    ws.onmessage = (event) => {
      const message = JSON.parse(event.data);
      
      if (message.type === 'sensor_update') {
        setSensorData(message.data);
        setSensorHistory(prev => [...prev.slice(-49), message.data]);
      } else if (message.type === 'device_update') {
        setDeviceStatus(message.data);
      } else if (message.type === 'alert') {
        handleAlert(message);
      }
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
    
    ws.onclose = () => {
      console.log('WebSocket closed, reconnecting...');
      setTimeout(connectWebSocket, 5000);
    };
    
    wsRef.current = ws;
  };

  const handleAlert = (message) => {
    if (message.alert_type === 'gas') {
      setShowGasAlert(true);
      playAlertSound();
      requestNotificationPermission('Gas Leak Detected!', message.data.message);
      setTimeout(() => setShowGasAlert(false), 10000);
    } else if (message.alert_type === 'rain') {
      setShowRainAlert(true);
      requestNotificationPermission('Rain Detected!', message.data.message);
      setTimeout(() => setShowRainAlert(false), 8000);
    }
    fetchAlerts();
    fetchLogs();
  };

  const playAlertSound = () => {
    if (!audioRef.current) {
      audioRef.current = new Audio('data:audio/wav;base64,UklGRnoGAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQoGAACBhYqFbF1fdJivrJBhNjVgodDbq2EcBj+a2/LDciUFLIHO8tiJNwgZaLvt559NEAxQp+PwtmMcBjiR1/LMeSwFJHfH8N2QQAoUXrTp66hVFApGn+DyvmwhBjGM0/HRgDQGHm7A7+OZSA0PVqzn77BdGAg+muD0xHEoCCN9zPLaizsIHGe78OScTgwOUKXh8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8bllHAU5k9nzy34wBSh+zPLciTYIF2m98OWdSQ0OUqfj8Q==');
    }
    audioRef.current.play().catch(() => {});
  };

  const requestNotificationPermission = (title, body) => {
    if ('Notification' in window && Notification.permission === 'granted') {
      new Notification(title, { body, icon: '/favicon.ico' });
    } else if ('Notification' in window && Notification.permission !== 'denied') {
      Notification.requestPermission().then(permission => {
        if (permission === 'granted') {
          new Notification(title, { body });
        }
      });
    }
  };

  const fetchInitialData = async () => {
    try {
      const [sensorRes, deviceRes, alertsRes, logsRes, weatherRes, historyRes] = await Promise.all([
        axios.get(`${API}/sensor/current`, getAuthHeaders()),
        axios.get(`${API}/device/status`, getAuthHeaders()),
        axios.get(`${API}/alerts`, getAuthHeaders()),
        axios.get(`${API}/logs`, getAuthHeaders()),
        axios.get(`${API}/weather`, getAuthHeaders()),
        axios.get(`${API}/sensor/history`, getAuthHeaders())
      ]);
      
      setSensorData(sensorRes.data);
      setDeviceStatus(deviceRes.data);
      setAlerts(alertsRes.data);
      setLogs(logsRes.data);
      setWeather(weatherRes.data);
      setSensorHistory(historyRes.data.reverse());
    } catch (error) {
      if (error.response?.status === 401) {
        toast.error('Session expired. Please login again.');
        onLogout();
      }
    }
  };

  const fetchAlerts = async () => {
    try {
      const res = await axios.get(`${API}/alerts`, getAuthHeaders());
      setAlerts(res.data);
    } catch (error) {}
  };

  const fetchLogs = async () => {
    try {
      const res = await axios.get(`${API}/logs`, getAuthHeaders());
      setLogs(res.data);
    } catch (error) {}
  };

  const fetchWeather = async () => {
    try {
      const res = await axios.get(`${API}/weather`, getAuthHeaders());
      setWeather(res.data);
    } catch (error) {}
  };

  const handleDeviceControl = async (device, status, speed = null) => {
    try {
      await axios.post(`${API}/device/control`, 
        { device, status, speed },
        getAuthHeaders()
      );
      toast.success(`${device.toUpperCase()} ${status ? 'turned on' : 'turned off'}`);
      fetchLogs();
    } catch (error) {
      toast.error('Failed to control device');
    }
  };

  const gasChartData = {
    labels: sensorHistory.slice(-20).map((_, i) => `${i * 5}s`),
    datasets: [{
      label: 'Gas Level',
      data: sensorHistory.slice(-20).map(s => s.gas_level),
      borderColor: 'rgb(0, 245, 255)',
      backgroundColor: 'rgba(0, 245, 255, 0.1)',
      tension: 0.4
    }]
  };

  const rainChartData = {
    labels: sensorHistory.slice(-20).map((_, i) => `${i * 5}s`),
    datasets: [{
      label: 'Rain Status',
      data: sensorHistory.slice(-20).map(s => s.rain_detected ? 1 : 0),
      borderColor: 'rgb(0, 255, 136)',
      backgroundColor: 'rgba(0, 255, 136, 0.1)',
      stepped: true
    }]
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { 
        display: true,
        labels: { color: '#fff' }
      }
    },
    scales: {
      x: { 
        ticks: { color: '#888' },
        grid: { color: 'rgba(255,255,255,0.05)' }
      },
      y: { 
        ticks: { color: '#888' },
        grid: { color: 'rgba(255,255,255,0.05)' }
      }
    }
  };

  return (
    <div className="dashboard" data-testid="dashboard-container">
      {showGasAlert && (
        <div className="alert-popup gas-alert" data-testid="gas-alert-popup">
          <div className="alert-icon">⚠️</div>
          <div className="alert-content">
            <h3>GAS LEAK DETECTED!</h3>
            <p>Gas level: {sensorData.gas_level}</p>
            <p>Take immediate action!</p>
          </div>
          <button onClick={() => setShowGasAlert(false)} data-testid="close-gas-alert">×</button>
        </div>
      )}

      {showRainAlert && (
        <div className="alert-popup rain-alert" data-testid="rain-alert-popup">
          <div className="alert-icon">🌧️</div>
          <div className="alert-content">
            <h3>RAIN DETECTED!</h3>
            <p>Rain sensor triggered</p>
          </div>
          <button onClick={() => setShowRainAlert(false)} data-testid="close-rain-alert">×</button>
        </div>
      )}

      <header className="dashboard-header">
        <div className="header-content">
          <div className="header-left">
            <div className="logo-small">
              <svg viewBox="0 0 24 24" fill="none">
                <path d="M12 2L2 7L12 12L22 7L12 2Z" stroke="currentColor" strokeWidth="2"/>
                <path d="M2 17L12 22L22 17" stroke="currentColor" strokeWidth="2"/>
                <path d="M2 12L12 17L22 12" stroke="currentColor" strokeWidth="2"/>
              </svg>
            </div>
            <div>
              <h1>AetherGuard HomeHub</h1>
              <p>Welcome, {user?.username}</p>
            </div>
          </div>
          <Button onClick={onLogout} variant="outline" data-testid="logout-button">Logout</Button>
        </div>
      </header>

      <main className="dashboard-main">
        <section className="hero-section">
          <h2>Intelligent Climate & Safety Control</h2>
          <p>Real-time monitoring and smart home automation</p>
        </section>

        {weather && (
          <div className="weather-widget" data-testid="weather-widget">
            <div className="weather-icon">🌤️</div>
            <div className="weather-info">
              <div className="weather-temp">{weather.temperature}°C</div>
              <div className="weather-condition">{weather.condition}</div>
            </div>
            <div className="weather-details">
              <span>Humidity: {weather.humidity}%</span>
              <span>Wind: {weather.wind_speed} km/h</span>
            </div>
          </div>
        )}

        <div className="sensor-grid">
          <div className={`sensor-card ${sensorData.gas_level > 300 ? 'gas-danger' : ''}`} data-testid="gas-sensor-card">
            <div className="sensor-icon">💨</div>
            <div className="sensor-info">
              <h3>Gas Level</h3>
              <div className="sensor-value">{sensorData.gas_level}</div>
              <div className="sensor-status">{sensorData.gas_level > 300 ? 'DANGER' : 'Normal'}</div>
            </div>
          </div>

          <div className={`sensor-card ${sensorData.rain_detected ? 'rain-active' : ''}`} data-testid="rain-sensor-card">
            <div className="sensor-icon">🌧️</div>
            <div className="sensor-info">
              <h3>Rain Sensor</h3>
              <div className="sensor-value">{sensorData.rain_detected ? 'Raining' : 'Not Raining'}</div>
              <div className="sensor-status">{sensorData.rain_detected ? 'Active' : 'Inactive'}</div>
            </div>
          </div>

          <div className="sensor-card" data-testid="temperature-sensor-card">
            <div className="sensor-icon">🌡️</div>
            <div className="sensor-info">
              <h3>Temperature</h3>
              <div className="sensor-value">{sensorData.temperature}°C</div>
              <div className="sensor-status">Normal</div>
            </div>
          </div>

          <div className="sensor-card" data-testid="humidity-sensor-card">
            <div className="sensor-icon">💧</div>
            <div className="sensor-info">
              <h3>Humidity</h3>
              <div className="sensor-value">{sensorData.humidity}%</div>
              <div className="sensor-status">Normal</div>
            </div>
          </div>
        </div>

        <section className="controls-section">
          <h2>Smart Controls</h2>
          <div className="controls-grid">
            <div className="control-card" data-testid="led-control-card">
              <div className="control-header">
                <div className="control-icon">💡</div>
                <h3>LED Light</h3>
              </div>
              <div className="control-status">
                <span>Status: {deviceStatus.led_status ? 'ON' : 'OFF'}</span>
                <Switch
                  data-testid="led-switch"
                  checked={deviceStatus.led_status}
                  onCheckedChange={(checked) => handleDeviceControl('led', checked)}
                />
              </div>
            </div>

            <div className="control-card" data-testid="fan-control-card">
              <div className="control-header">
                <div className="control-icon">🌀</div>
                <h3>Fan</h3>
              </div>
              <div className="control-status">
                <span>Status: {deviceStatus.fan_status ? 'ON' : 'OFF'}</span>
                <Switch
                  data-testid="fan-switch"
                  checked={deviceStatus.fan_status}
                  onCheckedChange={(checked) => handleDeviceControl('fan', checked, deviceStatus.fan_speed)}
                />
              </div>
              {deviceStatus.fan_status && (
                <div className="fan-speed-control">
                  <label>Speed: {deviceStatus.fan_speed}%</label>
                  <Slider
                    data-testid="fan-speed-slider"
                    value={[deviceStatus.fan_speed]}
                    onValueChange={(value) => {
                      setDeviceStatus({...deviceStatus, fan_speed: value[0]});
                    }}
                    onValueCommit={(value) => {
                      handleDeviceControl('fan', true, value[0]);
                    }}
                    max={100}
                    step={10}
                  />
                </div>
              )}
            </div>
          </div>
        </section>

        <section className="charts-section">
          <h2>Analytics</h2>
          <div className="charts-grid">
            <div className="chart-card" data-testid="gas-chart">
              <h3>Gas Level Over Time</h3>
              <div className="chart-container">
                <Line data={gasChartData} options={chartOptions} />
              </div>
            </div>
            <div className="chart-card" data-testid="rain-chart">
              <h3>Rain Detection Over Time</h3>
              <div className="chart-container">
                <Line data={rainChartData} options={chartOptions} />
              </div>
            </div>
          </div>
        </section>

        <section className="info-section">
          <div className="alerts-panel" data-testid="alerts-panel">
            <h2>Alert Center</h2>
            <div className="alerts-list">
              {alerts.length === 0 ? (
                <p className="no-data">No alerts</p>
              ) : (
                alerts.slice(0, 10).map((alert, i) => (
                  <div key={i} className={`alert-item ${alert.type}`} data-testid={`alert-item-${i}`}>
                    <div className="alert-badge">{alert.type === 'gas' ? '⚠️' : '🌧️'}</div>
                    <div className="alert-details">
                      <div className="alert-message">{alert.message}</div>
                      <div className="alert-time">{new Date(alert.timestamp).toLocaleString()}</div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="logs-panel" data-testid="logs-panel">
            <h2>System Logs</h2>
            <div className="logs-list">
              {logs.length === 0 ? (
                <p className="no-data">No logs</p>
              ) : (
                logs.slice(0, 10).map((log, i) => (
                  <div key={i} className="log-item" data-testid={`log-item-${i}`}>
                    <div className="log-time">{new Date(log.timestamp).toLocaleString()}</div>
                    <div className="log-action">{log.action}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
