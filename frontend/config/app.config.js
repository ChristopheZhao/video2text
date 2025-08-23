// 应用配置文件
// 可以根据不同环境设置不同的配置

const config = {
  development: {
    BACKEND_URL: 'http://127.0.0.1:8003',
    APP_NAME: 'VideoToText (开发)',
    DEBUG: true
  },
  production: {
    BACKEND_URL: 'https://your-domain.com/api',
    APP_NAME: 'VideoToText',
    DEBUG: false
  },
  // 本地测试配置
  local: {
    BACKEND_URL: 'http://127.0.0.1:8003',
    APP_NAME: 'VideoToText (本地)',
    DEBUG: true
  }
};

// 导出当前环境的配置
const currentEnv = process.env.NODE_ENV || 'development';
export default config[currentEnv] || config.development;

