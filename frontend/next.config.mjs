/** @type {import('next').NextConfig} */
const nextConfig = {
  experimental: {
    agentUpgrade: 'security',
  },
  turbopack: {
    root: process.cwd(),
  },
};

export default nextConfig;
