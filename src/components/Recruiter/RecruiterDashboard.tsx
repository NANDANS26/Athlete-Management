import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { FaUserTie, FaUsers, FaBell, FaRobot, FaFileContract, FaTrophy, FaCog, FaSearch } from 'react-icons/fa';
import Sidebar from './Sidebar';
import AthletePerformanceTracking from './AthletePerformanceTracking';
import GlobalScouting from './GlobalScouting';
import ContractManagement from './ContractManagement';
import NotificationsCenter from './NotificationsCenter';
import { recruiterService } from '../../services/recruiterService';
import Settings from '../Settings/Settings';
import CommunityPage from '../Community/CommunityPage';
import AIInsights from './AiInsights';

interface RecruiterData {
  fullName: string;
  organization: string;
  sportSpecialization: string;
  [key: string]: any;
}

interface QuickStat {
  icon: JSX.Element;
  label: string;
  value: number;
  trend?: 'up' | 'down' | 'stable';
  color: string;
}

const menuItems = [
  { icon: FaSearch, label: 'Global Scouting', id: 'scouting' },
  { icon: FaUsers, label: 'Athlete Performance Tracking', id: 'performance' },
  { icon: FaFileContract, label: 'Contract Management', id: 'contracts' },
  { icon: FaRobot, label: 'AiInsights', id: 'ai-insights' },
  { icon: FaBell, label: 'Notifications', id: 'notifications' },
  { icon: FaUserTie, label: 'Community', id: 'community' },
  { icon: FaCog, label: 'Settings', id: 'settings' },
];

const RecruiterDashboard = () => {
  const [recruiterData, setRecruiterData] = useState<RecruiterData | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeSection, setActiveSection] = useState('performance');
  const [aiRecommendations, setAiRecommendations] = useState<string[]>([]);

  // Quick stats data
  const quickStats: QuickStat[] = [
    {
      icon: <FaUsers className="text-primary" />,
      label: 'New Talents',
      value: 5,
      trend: 'up',
      color: 'primary'
    },
    {
      icon: <FaFileContract className="text-yellow-500" />,
      label: 'Pending Contracts',
      value: 2,
      trend: 'stable',
      color: 'yellow'
    },
    {
      icon: <FaBell className="text-red-500" />,
      label: 'Training Alerts',
      value: 3,
      trend: 'down',
      color: 'red'
    },
    {
      icon: <FaTrophy className="text-green-500" />,
      label: 'Successful Recruits',
      value: 12,
      trend: 'up',
      color: 'green'
    }
  ];

  useEffect(() => {
    const fetchRecruiterData = async () => {
      try {
        const prof = await recruiterService.getMyProfile();
        if (prof) {
          setRecruiterData({
            fullName: prof.fullName,
            organization: prof.organization,
            sportSpecialization: prof.sport_specialization || 'Multi-Sport',
          });
        }

        setAiRecommendations([
          'Rising star prospects show strong baseline consistency across test metrics',
          'Contract opportunity: Verified athletes available for representation inquiry',
          'Consent system active: Recruiter access requests enforce athlete data privacy'
        ]);
      } catch (error) {
        console.error('Error fetching recruiter data:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchRecruiterData();
  }, []);

  const renderContent = () => {
    if (loading) {
      return (
        <div className="flex items-center justify-center h-full">
          <div className="animate-spin rounded-full h-32 w-32 border-t-2 border-b-2 border-primary"></div>
        </div>
      );
    }

    if (!recruiterData) {
      return (
        <div className="flex items-center justify-center h-full">
          <p className="text-xl text-gray-400">No recruiter data found</p>
        </div>
      );
    }

    switch (activeSection) {
      case 'scouting':
        return <GlobalScouting />;
      case 'performance':
        return <AthletePerformanceTracking />;
      case 'contracts':
        return <ContractManagement />;
      case 'ai-insights':
        return <AIInsights />;
      case 'settings':
        return <Settings />;
      case 'community':
        return <CommunityPage />;
      case 'notifications':
        return <NotificationsCenter />;
      default:
        return <AthletePerformanceTracking />;
    }
  };

  return (
    <div className="flex h-screen bg-dark overflow-hidden">
      {/* Sidebar Navigation */}
      <Sidebar menuItems={menuItems} activeSection={activeSection} onSectionChange={setActiveSection} />

      <main className="flex-1 overflow-y-auto p-8">
        {/* Welcome Section */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-8"
        >
          <h1 className="text-3xl font-bold mb-2">Welcome, {recruiterData?.fullName}! 👋</h1>
          <p className="text-gray-400">
            {recruiterData?.organization} • {recruiterData?.sportSpecialization} Specialist
          </p>
        </motion.div>

        {/* Quick Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          {quickStats.map((stat, index) => (
            <motion.div
              key={index}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.1 }}
              className="bg-white/10 p-6 rounded-xl"
            >
              <div className="flex items-center gap-4">
                <div className="text-2xl">{stat.icon}</div>
                <div>
                  <h3 className="text-lg font-semibold">{stat.label}</h3>
                  <div className="flex items-center gap-2">
                    <p className="text-2xl font-bold">{stat.value}</p>
                    {stat.trend === 'up' && (
                      <span className="text-green-500 text-sm">↑ 12%</span>
                    )}
                    {stat.trend === 'down' && (
                      <span className="text-red-500 text-sm">↓ 5%</span>
                    )}
                    {stat.trend === 'stable' && (
                      <span className="text-yellow-500 text-sm">→</span>
                    )}
                  </div>
                </div>
              </div>
            </motion.div>
          ))}
        </div>

        {/* AI Recommendations */}
        {activeSection === 'performance' && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="bg-white/10 p-6 rounded-xl mb-8"
          >
            <div className="flex items-center gap-3 mb-4">
              <FaRobot className="text-2xl text-primary" />
              <h2 className="text-xl font-semibold">AI Insights</h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {aiRecommendations.map((recommendation, index) => (
                <motion.div
                  key={index}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.1 }}
                  className="bg-white/5 p-4 rounded-lg"
                >
                  <p className="text-gray-300">{recommendation}</p>
                </motion.div>
              ))}
            </div>
          </motion.div>
        )}

        {/* Render the selected section */}
        {renderContent()}
      </main>
    </div>
  );
};

export default RecruiterDashboard;