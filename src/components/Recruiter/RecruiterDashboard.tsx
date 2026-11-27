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

  const currentMenuItem = menuItems.find((item) => item.id === activeSection) || menuItems[0];

  const renderContent = () => {
    if (loading) {
      return (
        <div className="flex flex-col items-center justify-center h-[50vh] gap-4">
          <div className="animate-spin rounded-full h-14 w-14 border-2 border-white/10 border-t-primary"></div>
          <p className="text-sm text-gray-400 tracking-wide">Loading scouting workspace...</p>
        </div>
      );
    }

    if (!recruiterData) {
      return (
        <div className="pro-card p-10 text-center max-w-md mx-auto mt-12">
          <p className="text-lg font-semibold text-gray-200 mb-1">No recruiter data found</p>
          <p className="text-sm text-gray-400">Complete your recruiter profile to access talent pipelines.</p>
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
    <div className="flex h-screen bg-dark text-gray-100 overflow-hidden">
      {/* Sidebar Navigation */}
      <Sidebar menuItems={menuItems} activeSection={activeSection} onSectionChange={setActiveSection} />

      <main className="flex-1 overflow-y-auto bg-[radial-gradient(ellipse_at_top_right,_rgba(100,108,255,0.10),_transparent_50%)]">
        {/* Sticky Top Workspace Header */}
        <header className="sticky top-0 z-20 px-8 py-4 bg-dark/80 backdrop-blur-xl border-b border-white/[0.06] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-xs font-medium uppercase tracking-wider text-gray-500">Recruiter Hub</span>
            <span className="text-gray-600">/</span>
            <span className="text-sm font-semibold text-white">{currentMenuItem.label}</span>
          </div>
          {recruiterData && (
            <div className="flex items-center gap-3">
              <span className="hidden sm:inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-primary/15 text-indigo-300 border border-primary/25">
                {recruiterData.sportSpecialization}
              </span>
              <div className="flex items-center gap-2.5 pl-3 border-l border-white/[0.08]">
                <div className="w-8 h-8 rounded-full bg-gradient-to-br from-primary to-indigo-400 flex items-center justify-center text-xs font-bold text-white">
                  {(recruiterData.fullName || 'R').charAt(0).toUpperCase()}
                </div>
                <div className="hidden md:block text-left">
                  <p className="text-xs font-semibold text-white leading-none">{recruiterData.fullName}</p>
                  <p className="text-[11px] text-gray-400 mt-0.5">{recruiterData.organization}</p>
                </div>
              </div>
            </div>
          )}
        </header>

        <div className="p-6 md:p-8 max-w-7xl mx-auto">
          {/* Welcome Section */}
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-8"
          >
            <h1 className="text-2xl md:text-3xl font-bold tracking-tight text-white mb-1.5">
              Welcome back, {recruiterData?.fullName}
            </h1>
            <p className="text-sm text-gray-400">
              {recruiterData?.organization} • {recruiterData?.sportSpecialization} Specialist
            </p>
          </motion.div>

          {/* Quick Stats Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5 mb-8">
            {quickStats.map((stat, index) => (
              <motion.div
                key={index}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: index * 0.06 }}
                className="pro-card-interactive p-5"
              >
                <div className="flex items-center justify-between mb-3">
                  <span className="text-xs font-medium uppercase tracking-wider text-gray-400">{stat.label}</span>
                  <div className="w-9 h-9 rounded-xl bg-white/[0.05] border border-white/[0.08] flex items-center justify-center text-lg">
                    {stat.icon}
                  </div>
                </div>
                <div className="flex items-baseline gap-2.5">
                  <p className="text-3xl font-bold text-white tabular-nums">{stat.value}</p>
                  {stat.trend === 'up' && (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      ↑ 12%
                    </span>
                  )}
                  {stat.trend === 'down' && (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-red-500/10 text-red-400 border border-red-500/20">
                      ↓ 5%
                    </span>
                  )}
                  {stat.trend === 'stable' && (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20">
                      → Stable
                    </span>
                  )}
                </div>
              </motion.div>
            ))}
          </div>

          {/* AI Recommendations */}
          {activeSection === 'performance' && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="pro-card p-6 mb-8"
            >
              <div className="flex items-center gap-3 mb-4">
                <div className="w-9 h-9 rounded-xl bg-primary/15 border border-primary/30 flex items-center justify-center">
                  <FaRobot className="text-lg text-primary" />
                </div>
                <div>
                  <h2 className="text-base font-semibold text-white">AI Scouting Insights</h2>
                  <p className="text-xs text-gray-400">Real-time talent signals and consent-verified alerts</p>
                </div>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {aiRecommendations.map((recommendation, index) => (
                  <motion.div
                    key={index}
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: index * 0.08 }}
                    className="bg-[#0b101b]/90 border border-white/[0.06] p-4 rounded-xl hover:border-primary/30 transition-colors"
                  >
                    <p className="text-sm text-gray-300 leading-relaxed">{recommendation}</p>
                  </motion.div>
                ))}
              </div>
            </motion.div>
          )}

          {/* Render the selected section */}
          {renderContent()}
        </div>
      </main>
    </div>
  );
};

export default RecruiterDashboard;