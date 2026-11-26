import React, { useState, useEffect, useCallback } from 'react';
import { motion } from 'framer-motion';
import {
  FaGoogle, FaHeart, FaPlus,
  FaSync, FaBolt,
  FaExclamationTriangle, FaSpinner, FaApple, FaAndroid, FaShieldAlt, FaChartLine
} from 'react-icons/fa';
import { useWearableStore } from '../services/wearableStore';
import { integrationService, ACWRData } from '../../services/integrationService';

interface DeviceItem {
  id: string;
  name: string;
  icon: React.ReactNode;
  connected: boolean;
  lastSync?: string;
  batteryLevel?: number;
  type: string;
  isConfigured: boolean;
  requiresMobileBridge: boolean;
  supportedCategories: string[];
}

const WearableSync = () => {
  const [providers, setProviders] = useState<DeviceItem[]>([
    {
      id: 'strava',
      name: 'Strava',
      icon: <FaBolt className="text-orange-500" />,
      connected: false,
      type: 'strava',
      isConfigured: false,
      requiresMobileBridge: false,
      supportedCategories: ['activities', 'gps_routes', 'heart_rate', 'workload'],
    },
    {
      id: 'google_health',
      name: 'Google Health',
      icon: <FaGoogle className="text-blue-500" />,
      connected: false,
      type: 'google_health',
      isConfigured: false,
      requiresMobileBridge: false,
      supportedCategories: ['steps', 'resting_heart_rate', 'sleep', 'sessions'],
    },
    {
      id: 'health_connect',
      name: 'Android Health Connect',
      icon: <FaAndroid className="text-green-500" />,
      connected: false,
      type: 'health_connect',
      isConfigured: true,
      requiresMobileBridge: true,
      supportedCategories: ['steps', 'heart_rate', 'sleep_sessions', 'exercise'],
    },
    {
      id: 'healthkit',
      name: 'Apple HealthKit',
      icon: <FaApple className="text-gray-300" />,
      connected: false,
      type: 'healthkit',
      isConfigured: true,
      requiresMobileBridge: true,
      supportedCategories: ['workouts', 'heart_rate_samples', 'sleep_analysis'],
    },
    {
      id: 'bluetooth',
      name: 'Bluetooth Heart Rate Sensor',
      icon: <FaHeart className="text-red-500" />,
      connected: false,
      type: 'bluetooth',
      isConfigured: true,
      requiresMobileBridge: false,
      supportedCategories: ['live_heart_rate'],
    },
  ]);

  const [syncingProvider, setSyncingProvider] = useState<string | null>(null);
  const [connectingProvider, setConnectingProvider] = useState<string | null>(null);
  const [isBluetoothConnecting, setIsBluetoothConnecting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ text: string; type: 'success' | 'warning' | 'error' } | null>(null);
  const [acwrData, setAcwrData] = useState<ACWRData | null>(null);

  const {
    connectedDevice,
    setConnectedDevice,
    clearHealthMetrics
  } = useWearableStore();

  // Load provider configurations and live connections from backend API
  const loadIntegrations = useCallback(async () => {
    try {
      const [backendProviders, backendConnections, acwr] = await Promise.allSettled([
        integrationService.getProviders(),
        integrationService.getConnections(),
        integrationService.getWorkloadACWR(),
      ]);

      if (backendProviders.status === 'fulfilled' && backendConnections.status === 'fulfilled') {
        const provMap = new Map(backendProviders.value.map(p => [p.id, p]));
        const connMap = new Map(backendConnections.value.map(c => [c.provider, c]));

        setProviders(prev => prev.map(dev => {
          const pInfo = provMap.get(dev.id);
          const cInfo = connMap.get(dev.id);
          return {
            ...dev,
            isConfigured: pInfo ? pInfo.isConfigured : dev.isConfigured,
            requiresMobileBridge: pInfo ? pInfo.requiresMobileBridge : dev.requiresMobileBridge,
            connected: cInfo ? cInfo.isConnected : (dev.id === 'bluetooth' ? dev.connected : false),
            lastSync: cInfo?.lastSyncedAt,
            batteryLevel: cInfo?.batteryLevel,
          };
        }));
      }

      if (acwr.status === 'fulfilled') {
        setAcwrData(acwr.value);
      }
    } catch (err) {
      console.error('Failed to load wearable integrations:', err);
    }
  }, []);

  useEffect(() => {
    loadIntegrations();
  }, [loadIntegrations]);

  // Connect handler
  const handleDeviceConnect = async (deviceType: string) => {
    setStatusMessage(null);

    if (deviceType === 'bluetooth') {
      handleBluetoothConnect();
      return;
    }

    const providerItem = providers.find(p => p.type === deviceType);
    if (providerItem?.requiresMobileBridge) {
      setStatusMessage({
        text: `${providerItem.name} requires the native mobile companion app bridge to sync directly from your device. Ingest endpoints (/api/v1/integrations/${deviceType}/ingest) are active on the backend.`,
        type: 'warning',
      });
      return;
    }

    try {
      setConnectingProvider(deviceType);
      const res = await integrationService.connectProvider(deviceType);
      if (res.authorization_url) {
        window.location.href = res.authorization_url;
      }
    } catch (error: any) {
      const detail = error?.response?.data?.detail || error.message || 'Failed to initiate OAuth connection.';
      setStatusMessage({
        text: detail,
        type: 'warning',
      });
    } finally {
      setConnectingProvider(null);
    }
  };

  // Disconnect handler
  const handleDeviceDisconnect = async (deviceType: string) => {
    try {
      if (deviceType !== 'bluetooth') {
        await integrationService.disconnectProvider(deviceType);
      }
      setProviders(prev => prev.map(p => p.type === deviceType ? { ...p, connected: false } : p));
      if (connectedDevice === deviceType) {
        setConnectedDevice(null);
        clearHealthMetrics();
      }
      setStatusMessage({ text: `Successfully disconnected ${deviceType}.`, type: 'success' });
      await loadIntegrations();
    } catch (error: any) {
      setStatusMessage({ text: 'Failed to disconnect: ' + (error?.response?.data?.detail || error.message), type: 'error' });
    }
  };

  // Sync handler
  const handleDeviceSync = async (deviceType: string) => {
    try {
      setSyncingProvider(deviceType);
      setStatusMessage(null);
      const res = await integrationService.syncProvider(deviceType);
      setStatusMessage({
        text: `Sync complete (${deviceType}): Discovered ${res.records_discovered}, Inserted ${res.records_inserted}, Updated ${res.records_updated}.`,
        type: 'success',
      });
      await loadIntegrations();
    } catch (error: any) {
      const detail = error?.response?.data?.detail || error.message || 'Sync failed.';
      setStatusMessage({ text: `Sync error: ${detail}`, type: 'error' });
    } finally {
      setSyncingProvider(null);
    }
  };

  const handleBluetoothConnect = async () => {
    try {
      setIsBluetoothConnecting(true);
      if (!navigator.bluetooth) {
        setStatusMessage({ text: 'Web Bluetooth API is not supported in this browser.', type: 'warning' });
        return;
      }
      const device = await navigator.bluetooth.requestDevice({
        filters: [{ services: ['heart_rate'] }]
      });
      setProviders(prev => prev.map(d => d.type === 'bluetooth' ? { ...d, connected: true, name: device.name || 'Bluetooth Sensor' } : d));
      setConnectedDevice('bluetooth');
      setStatusMessage({ text: `Connected to Bluetooth sensor: ${device.name || 'Heart Rate Device'}`, type: 'success' });
    } catch (error: any) {
      setStatusMessage({ text: 'Bluetooth connection cancelled or failed.', type: 'warning' });
    } finally {
      setIsBluetoothConnecting(false);
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div>
          <h1 className="text-3xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-white to-gray-400">
            Wearable Telemetry & Device Integrations
          </h1>
          <p className="text-gray-400 mt-1">
            Connect external providers and on-device health sensors to stream physiological data
          </p>
        </div>
        <button
          onClick={loadIntegrations}
          className="flex items-center gap-2 px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors text-sm"
        >
          <FaSync /> Refresh Status
        </button>
      </div>

      {/* Status / Alert Banner */}
      {statusMessage && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className={`p-4 rounded-xl flex items-center gap-3 ${
            statusMessage.type === 'success'
              ? 'bg-green-500/20 border border-green-500/30 text-green-300'
              : statusMessage.type === 'warning'
              ? 'bg-yellow-500/20 border border-yellow-500/30 text-yellow-300'
              : 'bg-red-500/20 border border-red-500/30 text-red-300'
          }`}
        >
          <FaExclamationTriangle />
          <span className="text-sm font-medium">{statusMessage.text}</span>
        </motion.div>
      )}

      {/* Provider Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {providers.map((device) => (
          <motion.div
            key={device.id}
            whileHover={{ scale: 1.01 }}
            className="bg-white/10 backdrop-blur-lg p-6 rounded-xl border border-white/5 flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-3">
                  <div className="text-3xl">{device.icon}</div>
                  <div>
                    <h3 className="font-semibold text-lg">{device.name}</h3>
                    <p className={`text-xs font-medium ${device.connected ? 'text-green-400' : 'text-gray-400'}`}>
                      {device.connected ? 'Connected & Active' : (device.isConfigured ? 'Available to Connect' : 'Unconfigured on Host')}
                    </p>
                  </div>
                </div>
              </div>

              {device.requiresMobileBridge && (
                <div className="bg-blue-500/10 border border-blue-500/20 text-blue-300 text-xs px-3 py-1.5 rounded mb-3 flex items-center gap-2">
                  <FaShieldAlt /> Mobile Bridge Required
                </div>
              )}

              {device.connected && device.lastSync && (
                <p className="text-xs text-gray-400 mb-4">
                  Last Synced: {new Date(device.lastSync).toLocaleString()}
                </p>
              )}

              <div className="flex flex-wrap gap-1.5 mb-4">
                {device.supportedCategories.map(cat => (
                  <span key={cat} className="text-[10px] px-2 py-0.5 rounded-full bg-white/5 text-gray-300 uppercase">
                    {cat.replace('_', ' ')}
                  </span>
                ))}
              </div>
            </div>

            <div className="flex gap-2 mt-4">
              {device.connected ? (
                <>
                  <button
                    onClick={() => handleDeviceSync(device.type)}
                    disabled={syncingProvider === device.type}
                    className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-blue-600/30 hover:bg-blue-600/50 text-blue-200 text-sm font-medium rounded-lg transition-colors"
                  >
                    {syncingProvider === device.type ? <FaSpinner className="animate-spin" /> : <FaSync />}
                    Sync Now
                  </button>
                  <button
                    onClick={() => handleDeviceDisconnect(device.type)}
                    className="px-3 py-2 bg-red-500/20 hover:bg-red-500/30 text-red-300 text-sm font-medium rounded-lg transition-colors"
                  >
                    Disconnect
                  </button>
                </>
              ) : (
                <button
                  onClick={() => handleDeviceConnect(device.type)}
                  disabled={connectingProvider === device.type || isBluetoothConnecting}
                  className={`w-full flex items-center justify-center gap-2 px-4 py-2 text-sm font-medium rounded-lg transition-colors ${
                    device.isConfigured
                      ? 'bg-primary/80 hover:bg-primary text-white'
                      : 'bg-white/10 text-gray-400 hover:bg-white/15'
                  }`}
                >
                  {connectingProvider === device.type ? <FaSpinner className="animate-spin" /> : <FaPlus />}
                  {device.requiresMobileBridge ? 'View Mobile Contract' : (device.isConfigured ? 'Connect Account' : 'Connect (Unconfigured)')}
                </button>
              )}
            </div>
          </motion.div>
        ))}
      </div>

      {/* Acute:Chronic Workload Ratio (ACWR) Monitoring Section */}
      <div className="bg-white/10 backdrop-blur-lg p-6 rounded-xl border border-white/5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <FaChartLine className="text-primary text-2xl" />
            <div>
              <h2 className="text-xl font-bold">Acute:Chronic Workload Ratio (ACWR)</h2>
              <p className="text-xs text-gray-400">Longitudinal workload progression from empirical activity records</p>
            </div>
          </div>
          {acwrData?.risk_band && (
            <span className={`px-3 py-1 text-xs font-bold uppercase rounded-full ${
              acwrData.risk_band === 'optimal'
                ? 'bg-green-500/20 text-green-400 border border-green-500/30'
                : acwrData.risk_band === 'elevated'
                ? 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30'
                : acwrData.risk_band === 'high_spike'
                ? 'bg-red-500/20 text-red-400 border border-red-500/30'
                : 'bg-gray-500/20 text-gray-300'
            }`}>
              {acwrData.risk_band.replace('_', ' ')}
            </span>
          )}
        </div>

        {acwrData && acwrData.status === 'calculated' ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
            <div className="bg-white/5 p-4 rounded-lg">
              <span className="text-xs text-gray-400">7-Day Acute Workload</span>
              <p className="text-2xl font-bold mt-1">{acwrData.acute_load_7d} <span className="text-sm font-normal text-gray-400">pts</span></p>
            </div>
            <div className="bg-white/5 p-4 rounded-lg">
              <span className="text-xs text-gray-400">28-Day Chronic Baseline</span>
              <p className="text-2xl font-bold mt-1">{acwrData.chronic_load_28d_weekly_avg} <span className="text-sm font-normal text-gray-400">pts/wk</span></p>
            </div>
            <div className="bg-white/5 p-4 rounded-lg">
              <span className="text-xs text-gray-400">ACWR Ratio</span>
              <p className="text-2xl font-bold mt-1 text-primary">{acwrData.acwr}x</p>
            </div>
          </div>
        ) : (
          <div className="p-4 bg-white/5 rounded-lg text-sm text-gray-400">
            {acwrData?.message || 'Sync activities or log training sessions to establish a 28-day workload baseline.'}
          </div>
        )}

        {acwrData?.recommendation && (
          <p className="text-xs text-gray-300 bg-white/5 p-3 rounded-lg border-l-2 border-primary">
            {acwrData.recommendation}
          </p>
        )}

        {/* Non-Diagnostic Operational Disclaimer */}
        <p className="text-[11px] text-gray-500 italic">
          {acwrData?.disclaimer || 'Notice: ACWR is an operational training load indicator and heuristic, not a medical injury diagnosis or clearance for play.'}
        </p>
      </div>

      {/* Data Provenance & Recruiter Consent Isolation Note */}
      <div className="bg-white/5 p-4 rounded-xl border border-white/5 flex items-start gap-3 text-xs text-gray-400">
        <FaShieldAlt className="text-primary text-xl shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-gray-300">Data Provenance & Privacy Boundary:</span>
          <p className="mt-0.5">
            Wearable telemetry and physiological measurements are stored with immutable source provenance.
            Raw heart rate, sleep duration, and recovery indicators are private by default and strictly isolated
            from recruiter access unless explicit, approved consent is granted.
          </p>
        </div>
      </div>
    </div>
  );
};

export default WearableSync;
