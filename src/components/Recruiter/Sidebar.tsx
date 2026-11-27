import { motion } from 'framer-motion';
import { IconType } from 'react-icons';
import { FaSignOutAlt, FaCompass } from 'react-icons/fa';
import { authService } from '../../services/authService';
import { useNavigate } from 'react-router-dom';

interface SidebarProps {
  menuItems: {
    icon: IconType;
    label: string;
    id: string;
  }[];
  activeSection: string;
  onSectionChange: (section: string) => void;
}

const Sidebar = ({ menuItems, activeSection, onSectionChange }: SidebarProps) => {
  const navigate = useNavigate();

  const handleSignOut = async () => {
    try {
      await authService.logout();
      navigate('/login');
    } catch (error) {
      console.error('Error signing out:', error);
    }
  };

  return (
    <motion.aside
      initial={{ x: -250 }}
      animate={{ x: 0 }}
      className="w-64 shrink-0 bg-[#0d1322]/95 backdrop-blur-xl border-r border-white/[0.08] flex flex-col"
    >
      <div className="h-full flex flex-col">
        {/* Brand Header */}
        <div className="px-5 py-5 border-b border-white/[0.07]">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-primary to-indigo-400 flex items-center justify-center shadow-glow-primary text-white">
              <FaCompass className="text-sm" aria-hidden="true" />
            </div>
            <div>
              <h2 className="text-lg font-bold tracking-tight text-white leading-tight">Recruiter Hub</h2>
              <span className="text-[11px] font-medium uppercase tracking-wider text-primary/90">
                Scouting OS
              </span>
            </div>
          </div>
        </div>

        {/* Navigation Links */}
        <nav aria-label="Recruiter Navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {menuItems.map(({ icon: Icon, label, id }) => {
            const isActive = activeSection === id;
            return (
              <motion.button
                key={id}
                whileHover={{ x: 3 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => onSectionChange(id)}
                aria-current={isActive ? 'page' : undefined}
                className={`relative w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 border
                  ${isActive
                    ? 'bg-gradient-to-r from-primary/20 via-primary/10 to-transparent text-white border-primary/35 shadow-sm'
                    : 'text-gray-400 border-transparent hover:text-gray-100 hover:bg-white/[0.05]'
                  }`}
              >
                {isActive && (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-primary shadow-[0_0_10px_#646cff]"
                  />
                )}
                <Icon className={`text-base shrink-0 ${isActive ? 'text-primary' : 'text-gray-400'}`} aria-hidden="true" />
                <span className="truncate">{label}</span>
              </motion.button>
            );
          })}
        </nav>

        {/* Footer Sign Out */}
        <div className="p-3 border-t border-white/[0.07]">
          <motion.button
            whileHover={{ x: 3 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleSignOut}
            className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium text-gray-400 hover:text-red-400 hover:bg-red-500/10 border border-transparent hover:border-red-500/20 transition-all duration-150"
          >
            <FaSignOutAlt className="text-base shrink-0" aria-hidden="true" />
            <span>Sign Out</span>
          </motion.button>
        </div>
      </div>
    </motion.aside>
  );
};

export default Sidebar;
