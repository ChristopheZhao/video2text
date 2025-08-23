import { useState, useCallback, useEffect } from 'react';
import { Upload, Card, Button, Select, Switch, Progress, Typography, Space, Divider, message, Dropdown, Modal, List } from 'antd';
import { 
  CloudUploadOutlined, 
  PlayCircleOutlined, 
  SettingOutlined,
  FileTextOutlined,
  HistoryOutlined,
  SoundOutlined,
  DownloadOutlined,
  CopyOutlined,
  CheckCircleOutlined,
  ExclamationCircleOutlined,
  DownOutlined
} from '@ant-design/icons';
import type { UploadProps } from 'antd';
import { apiClient } from './api';
import type { TranscriptionResult, TranscriptionOptions } from './api';
import { configManager } from './config';
import { historyManager } from './history';
import { ExportManager } from './export';
import './App.css';

const { Title, Text } = Typography;
const { Dragger } = Upload;

interface TranscriptionTask {
  id: string;
  filename: string;
  fileSize: number;
  status: 'uploading' | 'processing' | 'completed' | 'error';
  progress: number;
  provider: string;
  error?: string;
  serverMessage?: string;
  result?: TranscriptionResult;
}

function App() {
  const [currentTask, setCurrentTask] = useState<TranscriptionTask | null>(null);
  const [historyVisible, setHistoryVisible] = useState(false);
  const [historyRecords, setHistoryRecords] = useState<any[]>([]);
  const [settings, setSettings] = useState(() => {
    const config = configManager.getConfig();
    return {
      provider: config.default_provider,
      diarization: config.diarization_default,
      outputFormat: config.default_output_format
    };
  });
  const [backendStatus, setBackendStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const [pendingFile, setPendingFile] = useState<{
    file: File;
    onSuccess?: (response: any) => void;
    onError?: (error: Error) => void;
    onProgress?: (progress: { percent: number }) => void;
  } | null>(null);

  // 检查后端状态
  const checkBackendStatus = useCallback(async () => {
    setBackendStatus('checking');
    const health = await apiClient.healthCheck();
    setBackendStatus(health.status === 'ok' ? 'online' : 'offline');
    
    if (health.status !== 'ok') {
      message.error(`后端服务不可用: ${health.message || '未知错误'}`);
    }
  }, []);

  // 组件初始化时检查后端状态
  useEffect(() => {
    checkBackendStatus();
    return () => {
      // 卸载时清理SSE连接，避免资源泄漏
      apiClient.closeProgressStream();
    };
  }, [checkBackendStatus]);

  // 确认开始转写
  const handleConfirmTranscription = useCallback(async () => {
    if (!pendingFile) return;

    const { file: fileObj, onProgress } = pendingFile;
    const taskId = Date.now().toString();
    const newTask: TranscriptionTask = {
      id: taskId,
      filename: fileObj.name,
      fileSize: fileObj.size,
      status: 'uploading',
      progress: 0,
      provider: settings.provider
    };

    // 设置为当前任务
    setCurrentTask(newTask);

    // 文件上传区不再显示处理状态，专注于任务进度条

    try {
      // 关闭之前的SSE连接
      apiClient.closeProgressStream();
      
      const transcriptionOptions: TranscriptionOptions = {
        provider: settings.provider as any,
        diarization: settings.diarization
      };

      // 启动异步转写任务
      const { task_id } = await apiClient.startAsyncTranscription(fileObj, transcriptionOptions);
      
      // 更新任务ID
      setCurrentTask(prev => prev ? { ...prev, id: task_id } : null);

      // 创建SSE连接监听进度
      apiClient.createProgressStream(
        task_id,
        // 进度更新回调
        (update) => {
          let taskStatus: 'uploading' | 'processing' | 'completed' | 'error';
          if (update.status === 'processing') {
            taskStatus = 'processing';
          } else if (update.status === 'completed') {
            taskStatus = 'completed';
          } else {
            taskStatus = 'uploading';
          }
          
          setCurrentTask(prev => prev && prev.id === task_id ? { 
            ...prev, 
            progress: update.progress || 0,
            status: taskStatus,
            serverMessage: update.message || prev.serverMessage
          } : prev);
          onProgress?.({ percent: update.progress || 0 });
        },
        // 完成回调
        (result) => {
          console.log('转写完成，收到结果:', result);
          setCurrentTask(prev => prev && prev.id === task_id ? { 
            ...prev, 
            status: 'completed' as const,
            progress: 100,
            serverMessage: '转写完成',
            result
          } : prev);
          
          // 添加到历史记录
          historyManager.addRecord(fileObj.name, fileObj.size, result);
          message.success(`转写完成: ${fileObj.name}`);
          
          // 转写完成，文件上传区保持不变
        },
        // 错误回调
        (error) => {
          setCurrentTask(prev => prev && prev.id === task_id ? { 
            ...prev, 
            status: 'error', 
            error, 
            serverMessage: error 
          } : prev);
          message.error(`转写失败: ${error}`);
          
          // 转写失败，文件上传区保持不变
        }
      );

    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : '未知错误';
      setCurrentTask(prev => prev && prev.id === taskId ? { 
        ...prev, 
        status: 'error', 
        error: errorMessage 
      } : prev);
      message.error(`转写失败: ${errorMessage}`);
      
      // 转写异常，文件上传区保持不变
    }
  }, [pendingFile, settings]);

  const handleUpload: UploadProps['customRequest'] = useCallback(async (options: any) => {
    const { file, onSuccess, onError, onProgress } = options;
    
    if (backendStatus !== 'online') {
      message.error('后端服务不可用，请检查服务是否启动');
      onError?.(new Error('Backend service unavailable'));
      return;
    }

    const fileObj = file as File;
    
    // 保存待处理文件信息，等待用户确认
    setPendingFile({
      file: fileObj,
      onSuccess,
      onError, 
      onProgress
    });
    
    message.success(`文件已上传: ${fileObj.name}`);
    onSuccess?.('ok');
  }, [backendStatus]);

  // 导出功能
  const handleExport = useCallback((task: TranscriptionTask, format: 'txt' | 'srt' | 'json') => {
    if (!task.result) return;

    const baseFilename = ExportManager.getBaseFilename(task.filename);
    
    switch (format) {
      case 'txt':
        ExportManager.downloadTXT(task.result, baseFilename);
        break;
      case 'srt':
        ExportManager.downloadSRT(task.result, baseFilename);
        break;
      case 'json':
        ExportManager.downloadJSON(task.result, baseFilename);
        break;
    }
    
    message.success(`已导出 ${format.toUpperCase()} 文件`);
  }, []);

  // 复制文本到剪贴板
  const handleCopyText = useCallback(async (task: TranscriptionTask) => {
    if (!task.result) return;

    const text = ExportManager.exportAsTXT(task.result);
    const success = await ExportManager.copyToClipboard(text);
    
    if (success) {
      message.success('已复制到剪贴板');
    } else {
      message.error('复制失败');
    }
  }, []);

  // 清除当前任务
  const handleClearCurrentTask = useCallback(() => {
    setCurrentTask(null);
  }, []);

  // 显示历史记录
  const handleShowHistory = useCallback(() => {
    const records = historyManager.getRecords();
    setHistoryRecords(records);
    setHistoryVisible(true);
  }, []);

  // 关闭历史记录
  const handleCloseHistory = useCallback(() => {
    setHistoryVisible(false);
  }, []);

  return (
    <div className="app">
      <div className="header">
        <Title level={2}>
          <SoundOutlined /> VideoToText
        </Title>
        <Space>
          <Text type="secondary">智能视频转文字工具</Text>
          <div style={{ marginLeft: 16 }}>
            {backendStatus === 'checking' && <Text type="secondary">检查后端状态...</Text>}
            {backendStatus === 'online' && (
              <Text type="success">
                <CheckCircleOutlined /> 后端在线
              </Text>
            )}
            {backendStatus === 'offline' && (
              <Text type="danger">
                <ExclamationCircleOutlined /> 后端离线
              </Text>
            )}
            <Button 
              type="link" 
              size="small" 
              onClick={checkBackendStatus}
              loading={backendStatus === 'checking'}
            >
              刷新
            </Button>
          </div>
        </Space>
      </div>

      <div className="main-content">
        <div className="upload-section">
          <Card>
            {!pendingFile ? (
              <Dragger
                name="file"
                multiple={false}
                accept="video/*,audio/*"
                customRequest={handleUpload}
                showUploadList={false}
                disabled={backendStatus !== 'online'}
              >
                <p className="ant-upload-drag-icon">
                  <CloudUploadOutlined />
                </p>
                <p className="ant-upload-text">点击或拖拽视频文件到这里</p>
                <p className="ant-upload-hint">
                  支持 MP4, AVI, MOV, MP3, WAV 等格式
                </p>
              </Dragger>
            ) : (
              <div className="uploaded-file-display">
                <div className="file-info">
                  <div className="file-icon">
                    {pendingFile.file.type.startsWith('video/') ? 
                      <PlayCircleOutlined style={{ fontSize: 48, color: '#1890ff' }} /> :
                      <SoundOutlined style={{ fontSize: 48, color: '#52c41a' }} />
                    }
                  </div>
                  <div className="file-details">
                    <Text strong style={{ fontSize: 16 }}>{pendingFile.file.name}</Text>
                    <br />
                    <Text type="secondary">
                      {ExportManager.formatFileSize(pendingFile.file.size)} • 
                      {pendingFile.file.type.startsWith('video/') ? '视频文件' : '音频文件'}
                    </Text>
                  </div>
                </div>
                <div className="file-actions">
                  <Button 
                    icon={<CloudUploadOutlined />}
                    onClick={() => setPendingFile(null)}
                  >
                    重新选择
                  </Button>
                </div>
              </div>
            )}
          </Card>
        </div>



        <div className="settings-section">
          <Card 
            title={<><SettingOutlined /> 转换设置</>}
            size="small"
          >
            <Space direction="vertical" style={{ width: '100%' }}>
              <div>
                <Text strong>ASR提供商：</Text>
                <Select
                  value={settings.provider}
                  onChange={(value) => {
                    setSettings(prev => ({ ...prev, provider: value }));
                    configManager.updateConfig({ default_provider: value });
                  }}
                  style={{ width: 120, marginLeft: 8 }}
                >
                  <Select.Option value="baidu">百度</Select.Option>
                  <Select.Option value="aliyun">阿里云</Select.Option>
                  <Select.Option value="tencent">腾讯云</Select.Option>
                </Select>
              </div>
              
      <div>
                <Text strong>话者分离：</Text>
                <Switch
                  checked={settings.diarization}
                  onChange={(checked) => {
                    setSettings(prev => ({ ...prev, diarization: checked }));
                    configManager.updateConfig({ diarization_default: checked });
                  }}
                  style={{ marginLeft: 8 }}
                />
              </div>

      <div>                <Text strong>输出格式：</Text>
                <Select
                  value={settings.outputFormat}
                  onChange={(value) => {
                    setSettings(prev => ({ ...prev, outputFormat: value }));
                    configManager.updateConfig({ default_output_format: value });
                  }}
                  style={{ width: 100, marginLeft: 8 }}
                >
                  <Select.Option value="txt">TXT</Select.Option>
                  <Select.Option value="srt">SRT</Select.Option>
                  <Select.Option value="json">JSON</Select.Option>
                </Select>
              </div>
            </Space>
            
            {/* 开始转写按钮 */}
            {pendingFile && (
              <div style={{ marginTop: 24, textAlign: 'center' }}>
                <Button 
                  type="primary" 
                  size="large"
                  icon={<PlayCircleOutlined />}
                  onClick={handleConfirmTranscription}
                  disabled={backendStatus !== 'online'}
                >
                  开始转写
                </Button>
              </div>
            )}
          </Card>
        </div>

        {currentTask && (
          <div className="tasks-section">
            <Card title={<><PlayCircleOutlined /> 转换任务</>}>
              <div className="tasks-container">
                <Space direction="vertical" style={{ width: '100%' }}>
                  <Card key={currentTask.id} size="small" className="task-card">
                    <div className="task-header">
                      <div>
                        <Text strong>{currentTask.filename}</Text>
                        <Text type="secondary" style={{ marginLeft: 8 }}>
                          ({currentTask.provider} • {ExportManager.formatFileSize(currentTask.fileSize)})
                        </Text>
                      </div>
                      <Space>
                        <Button 
                          size="small" 
                          type="link" 
                          onClick={handleClearCurrentTask}
                        >
                          清除
                        </Button>
                      </Space>
                    </div>
                    
                    <Progress 
                      percent={currentTask.progress} 
                      status={currentTask.status === 'error' ? 'exception' : 
                             currentTask.status === 'completed' ? 'success' : 'active'}
                      format={() => {
                        switch (currentTask.status) {
                          case 'uploading': return '上传中...';
                          case 'processing': return '转换中...';
                          case 'completed': return '完成';
                          case 'error': return '失败';
                          default: return `${currentTask.progress}%`;
                        }
                      }}
                    />

                    {currentTask.error && (
                      <div style={{ marginTop: 8 }}>
                        <Text type="danger" style={{ fontSize: '12px' }}>
                          错误: {currentTask.error}
                        </Text>
                      </div>
                    )}

                    {currentTask.result && (
                      <div className="task-result">
                        <Divider orientation="left" plain>
                          <FileTextOutlined /> 转录结果 ({currentTask.result.segments?.length || 0} 个片段)
                        </Divider>
                        <div className="segments">
                          {currentTask.result.segments.map(segment => (
                            <div key={segment.index} className="segment">
                              <Text code>
                                [{ExportManager.formatTime(segment.start)}-{ExportManager.formatTime(segment.end)}]
                              </Text>
                              {segment.speaker && (
                                <Text type="secondary" style={{ marginLeft: 4 }}>
                                  [{segment.speaker}]
                                </Text>
                              )}
                              <Text style={{ marginLeft: 8 }}>{segment.text}</Text>
                            </div>
                          ))}
                        </div>
                        <div className="task-actions">
                          <Button 
                            size="small" 
                            icon={<CopyOutlined />}
                            onClick={() => handleCopyText(currentTask)}
                          >
                            复制文本
                          </Button>
                          <Dropdown
                            menu={{
                              items: [
                                {
                                  key: 'txt',
                                  label: '导出 TXT',
                                  icon: <FileTextOutlined />,
                                  onClick: () => handleExport(currentTask, 'txt')
                                },
                                {
                                  key: 'srt',
                                  label: '导出 SRT',
                                  icon: <SoundOutlined />,
                                  onClick: () => handleExport(currentTask, 'srt')
                                },
                                {
                                  key: 'json',
                                  label: '导出 JSON',
                                  icon: <SettingOutlined />,
                                  onClick: () => handleExport(currentTask, 'json')
                                }
                              ]
                            }}
                            placement="bottomLeft"
                          >
                            <Button size="small" icon={<DownloadOutlined />}>
                              导出文件 <DownOutlined />
                            </Button>
                          </Dropdown>
                        </div>
                      </div>
                    )}
                  </Card>
                </Space>
              </div>
            </Card>
          </div>
        )}
      </div>

      <div className="footer">
        <Button icon={<HistoryOutlined />} type="text" onClick={handleShowHistory}>
          查看历史
        </Button>
      </div>

      {/* 历史记录模态框 */}
      <Modal
        title={<><HistoryOutlined /> 转写历史记录</>}
        open={historyVisible}
        onCancel={handleCloseHistory}
        footer={null}
        width={800}
        style={{ top: 20 }}
      >
        <List
          dataSource={historyRecords}
          renderItem={(record: any) => (
            <List.Item
              actions={[
                <Button 
                  size="small" 
                  type="link"
                  onClick={() => {
                    // 查看详情功能
                    message.info('查看详情功能开发中...');
                  }}
                >
                  查看详情
                </Button>,
                <Dropdown
                  menu={{
                    items: [
                      {
                        key: 'txt',
                        label: '导出 TXT',
                        icon: <FileTextOutlined />,
                        onClick: () => {
                          const baseFilename = ExportManager.getBaseFilename(record.filename);
                          ExportManager.downloadTXT(record.result, baseFilename);
                        }
                      },
                      {
                        key: 'srt',
                        label: '导出 SRT', 
                        icon: <SoundOutlined />,
                        onClick: () => {
                          const baseFilename = ExportManager.getBaseFilename(record.filename);
                          ExportManager.downloadSRT(record.result, baseFilename);
                        }
                      },
                      {
                        key: 'json',
                        label: '导出 JSON',
                        icon: <SettingOutlined />,
                        onClick: () => {
                          const baseFilename = ExportManager.getBaseFilename(record.filename);
                          ExportManager.downloadJSON(record.result, baseFilename);
                        }
                      }
                    ]
                  }}
                  placement="bottomLeft"
                >
                  <Button size="small" type="link">
                    导出 <DownOutlined />
                  </Button>
                </Dropdown>
              ]}
            >
              <List.Item.Meta
                avatar={<FileTextOutlined style={{ fontSize: 24, color: '#1890ff' }} />}
                title={record.filename}
                description={
                  <Space direction="vertical" size={0}>
                    <Text type="secondary">
                      {new Date(record.timestamp).toLocaleString()} • 
                      {ExportManager.formatFileSize(record.fileSize)} • 
                      {record.result?.segments?.length || 0} 个片段
                    </Text>
                    <Text type="secondary" ellipsis style={{ maxWidth: 400 }}>
                      {record.result?.segments?.[0]?.text || '无转写内容'}
                    </Text>
                  </Space>
                }
              />
            </List.Item>
          )}
          locale={{ emptyText: '暂无历史记录' }}
        />
      </Modal>
    </div>
  );
}

export default App;

