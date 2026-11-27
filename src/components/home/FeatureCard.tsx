import { motion } from 'framer-motion';
import { ReactNode } from 'react';

interface FeatureCardProps {
  icon: ReactNode;
  title: string;
  description: string;
  preview: string;
}

const FeatureCard = ({ icon, title, description, preview }: FeatureCardProps) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      className="group relative pro-card-interactive p-7 overflow-hidden"
    >
      <div className="flex flex-col items-center text-center gap-4">
        <div className="w-14 h-14 rounded-2xl bg-primary/15 border border-primary/25 flex items-center justify-center text-2xl text-primary group-hover:scale-110 transition-transform duration-300">
          {icon}
        </div>
        <h3 className="text-lg font-semibold text-white">{title}</h3>
        <p className="text-sm text-gray-400 leading-relaxed">{description}</p>
      </div>

      <div className="absolute inset-0 bg-[#0d1322]/95 backdrop-blur-md opacity-0 group-hover:opacity-100 transition-opacity duration-300 rounded-2xl flex flex-col items-center justify-center p-6 border border-primary/40">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-primary mb-2">Live Preview</span>
        <p className="text-sm text-gray-100 text-center leading-relaxed">{preview}</p>
      </div>
    </motion.div>
  );
};

export default FeatureCard;