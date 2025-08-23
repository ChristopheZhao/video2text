const { app, BrowserWindow, shell } = require('electron');
const path = require('path');
const fs = require('fs');

// 保持对窗口对象的全局引用，如果不这样做，当 JavaScript 对象被垃圾回收时，窗口会自动关闭
let mainWindow;

// 加载应用配置
function loadAppConfig() {
  try {
    const configPath = path.join(__dirname, 'app-config.json');
    if (fs.existsSync(configPath)) {
      const configData = fs.readFileSync(configPath, 'utf8');
      const config = JSON.parse(configData);
      console.log(`[Config] 后端地址: ${config.backend_url}`);
      return config;
    }
  } catch (error) {
    console.warn('[Config] 配置文件加载失败:', error);
  }
  
  // 返回默认配置
  return {
    backend_url: 'http://127.0.0.1:8003',
    app_name: 'VideoToText',
    debug: false
  };
}

function createWindow() {
  // 加载配置
  const appConfig = loadAppConfig();
  
  // 创建浏览器窗口
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    minWidth: 800,
    minHeight: 600,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      enableRemoteModule: false,
      webSecurity: true
    },
    // icon: path.join(__dirname, 'assets', 'icon.png'), // 可选：添加应用图标（暂时注释掉）
    title: appConfig.app_name || 'VideoToText - 智能视频转文字工具',
    show: false // 先不显示，等加载完成后再显示
  });

  // 注入配置到前端
  mainWindow.webContents.once('dom-ready', () => {
    mainWindow.webContents.executeJavaScript(`
      window.APP_CONFIG = ${JSON.stringify(appConfig)};
    `);
  });

  // 开发模式：加载开发服务器
  if (process.env.NODE_ENV === 'development') {
    mainWindow.loadURL('http://localhost:5173');
    // 打开开发者工具
    if (appConfig.debug) {
      mainWindow.webContents.openDevTools();
    }
  } else {
    // 生产模式：加载frontend构建后的文件
    mainWindow.loadFile(path.join(__dirname, '..', 'frontend', 'dist', 'index.html'));
    // 如果配置了调试模式，打开开发者工具
    if (appConfig.debug) {
      mainWindow.webContents.openDevTools();
    }
  }

  // 窗口准备好后显示
  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
  });

  // 当窗口被关闭时发出
  mainWindow.on('closed', () => {
    mainWindow = null;
  });

  // 处理外部链接
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });
}



// 当 Electron 完成初始化并准备创建浏览器窗口时调用此方法
app.whenReady().then(() => {
  createWindow();

  app.on('activate', () => {
    // 在 macOS 上，当点击 dock 图标并且没有其他窗口打开时，通常会重新创建一个窗口
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

// 当所有窗口都关闭时退出应用
app.on('window-all-closed', () => {
  // 在 macOS 上，应用和它们的菜单栏通常会保持活跃状态，直到用户明确地使用 Cmd + Q 退出
  if (process.platform !== 'darwin') {
    app.quit();
  }
});












