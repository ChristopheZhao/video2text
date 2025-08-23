// 应用配置管理
export interface AppConfig {
  // 后端基础地址（SSE 流式接口，8003）
  backend_base_url: string;
  default_provider: 'baidu' | 'aliyun' | 'tencent';
  default_output_format: 'txt' | 'srt' | 'json';
  diarization_default: boolean;
  // 是否使用自定义后端地址
  use_custom_backend: boolean;
}

// 从环境变量或配置中获取后端地址
function getDefaultBackendUrl(): string {
  // 1. 优先使用环境变量
  if (import.meta.env.VITE_BACKEND_URL) {
    return import.meta.env.VITE_BACKEND_URL;
  }
  
  // 2. 检查是否有全局配置
  if (typeof window !== 'undefined' && (window as any).APP_CONFIG?.BACKEND_URL) {
    return (window as any).APP_CONFIG.BACKEND_URL;
  }
  
  // 3. 检查是否在浏览器环境中运行
  if (typeof window !== 'undefined') {
    // 如果是从 localhost 或 127.0.0.1 访问，使用本地后端
    if (window.location.hostname === 'localhost' || 
        window.location.hostname === '127.0.0.1' || 
        window.location.protocol === 'file:') {
      return 'http://127.0.0.1:8003';
    }
  }
  
  // 4. 默认使用本地后端
  return 'http://127.0.0.1:8003';
}

export const DEFAULT_CONFIG: AppConfig = {
  backend_base_url: getDefaultBackendUrl(),
  default_provider: 'baidu',
  default_output_format: 'srt',
  diarization_default: false,
  use_custom_backend: false,
};

// 本地存储键名
const CONFIG_KEY = 'videototext_config';

export class ConfigManager {
  private config: AppConfig;

  constructor() {
    this.config = this.loadConfig();
  }

  private loadConfig(): AppConfig {
    try {
      const stored = localStorage.getItem(CONFIG_KEY);
      if (stored) {
        const parsed = JSON.parse(stored);
        return { ...DEFAULT_CONFIG, ...parsed };
      }
    } catch (error) {
      console.warn('Failed to load config from localStorage:', error);
    }
    return { ...DEFAULT_CONFIG };
  }

  public getConfig(): AppConfig {
    // 如果没有使用自定义后端，则实时检测
    if (!this.config.use_custom_backend) {
      return { 
        ...this.config, 
        backend_base_url: getDefaultBackendUrl() 
      };
    }
    return { ...this.config };
  }

  public updateConfig(updates: Partial<AppConfig>): void {
    this.config = { ...this.config, ...updates };
    this.saveConfig();
  }

  private saveConfig(): void {
    try {
      localStorage.setItem(CONFIG_KEY, JSON.stringify(this.config));
    } catch (error) {
      console.error('Failed to save config to localStorage:', error);
    }
  }

  public resetConfig(): void {
    this.config = { ...DEFAULT_CONFIG };
    this.saveConfig();
  }
}

// 全局配置实例
export const configManager = new ConfigManager();





