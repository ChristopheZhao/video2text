// API调用模块
import { configManager } from './config';

export interface TranscriptionSegment {
  index: number;
  start: number;
  end: number;
  text: string;
  speaker?: string;
  channel?: number;
}

export interface TranscriptionMeta {
  provider: string;
  task_id: string;
  language: string;
  diarization: boolean;
  oss_object_key?: string;
  oss_url?: string;
}

export interface TranscriptionResult {
  meta: TranscriptionMeta;
  segments: TranscriptionSegment[];
}

export interface TranscriptionOptions {
  provider: 'baidu' | 'aliyun' | 'tencent';
  diarization: boolean;
  format_hint?: string;
  sample_rate?: number;
}

export class APIClient {
  private baseUrl: string;
  private currentEventSource: EventSource | null = null;

  constructor() {
    const cfg = configManager.getConfig();
    this.baseUrl = cfg.backend_base_url;
  }

  // 启动异步转写任务
  public async startAsyncTranscription(
    file: File,
    options: TranscriptionOptions
  ): Promise<{ task_id: string; message: string }> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('provider', options.provider);
    formData.append('diarization', options.diarization.toString());
    
    if (options.format_hint) {
      formData.append('format_hint', options.format_hint);
    }
    if (options.sample_rate) {
      formData.append('sample_rate', options.sample_rate.toString());
    }

    const response = await fetch(`${this.baseUrl}/transcribe-async`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    return response.json();
  }

  // SSE进度监听
  public createProgressStream(
    taskId: string,
    onProgress: (update: any) => void,
    onComplete: (result: any) => void,
    onError: (error: string) => void
  ): EventSource {
    // 关闭之前的连接
    if (this.currentEventSource) {
      this.currentEventSource.close();
    }
    
    const eventSource = new EventSource(`${this.baseUrl}/progress/${taskId}`);
    this.currentEventSource = eventSource;

    eventSource.onmessage = (event) => {
      try {
        const update = JSON.parse(event.data);
        
        onProgress(update);

        if (update.status === 'completed') {
          onComplete(update.result);
          eventSource.close();
          this.currentEventSource = null;
        } else if (update.status === 'error') {
          onError(update.message || update.error);
          eventSource.close();
          this.currentEventSource = null;
        }
      } catch (error) {
        console.error('解析SSE数据失败:', error);
        onError('数据解析错误');
        eventSource.close();
      }
    };

    eventSource.onerror = (error) => {
      console.error('SSE连接错误:', error);
      onError('连接服务器失败');
      eventSource.close();
      this.currentEventSource = null;
    };

    return eventSource;
  }

  public updateBaseUrl(url: string): void {
    this.baseUrl = url;
  }

  // 仅使用一个后端基址（8003）

  // 关闭当前SSE连接
  public closeProgressStream(): void {
    if (this.currentEventSource) {
      this.currentEventSource.close();
      this.currentEventSource = null;
    }
  }

  // 健康检查
  public async healthCheck(): Promise<{ status: string; message?: string }> {
    try {
      const response = await fetch(`${this.baseUrl}/health`);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      return await response.json();
    } catch (error) {
      return {
        status: 'error',
        message: error instanceof Error ? error.message : 'Unknown error'
      };
    }
  }

  // 音频转写
  public async transcribeAudio(
    file: File,
    options: TranscriptionOptions,
    onProgress?: (progress: number) => void
  ): Promise<TranscriptionResult> {
    return this.uploadAndTranscribe(`${this.baseUrl}/transcribe`, file, options, onProgress);
  }

  // 视频转文字
  public async transcribeVideo(
    file: File,
    options: TranscriptionOptions,
    onProgress?: (progress: number) => void
  ): Promise<TranscriptionResult> {
    return this.uploadAndTranscribe(`${this.baseUrl}/video2text`, file, options, onProgress);
  }

  private async uploadAndTranscribe(
    url: string,
    file: File,
    options: TranscriptionOptions,
    onProgress?: (progress: number) => void
  ): Promise<TranscriptionResult> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('provider', options.provider);
    formData.append('diarization', options.diarization.toString());
    
    if (options.format_hint) {
      formData.append('format_hint', options.format_hint);
    }
    if (options.sample_rate) {
      formData.append('sample_rate', options.sample_rate.toString());
    }

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();

      // 上传进度
      xhr.upload.addEventListener('progress', (event) => {
        if (event.lengthComputable) {
          const progress = Math.round((event.loaded / event.total) * 100);
          onProgress?.(progress);
        }
      });

      xhr.addEventListener('load', () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            const result = JSON.parse(xhr.responseText);
            resolve(result);
          } catch (error) {
            reject(new Error('Invalid JSON response'));
          }
        } else {
          reject(new Error(`HTTP ${xhr.status}: ${xhr.statusText}`));
        }
      });

      xhr.addEventListener('error', () => {
        reject(new Error('Network error'));
      });

      xhr.addEventListener('timeout', () => {
        reject(new Error('Request timeout'));
      });

      xhr.open('POST', url);
      xhr.timeout = 30 * 60 * 1000; // 30分钟超时
      xhr.send(formData);
    });
  }
}

// 全局API客户端实例
export const apiClient = new APIClient();




