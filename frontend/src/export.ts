// 导出工具模块
import type { TranscriptionResult } from './api';

export class ExportManager {
  // 导出为TXT格式
  public static exportAsTXT(result: TranscriptionResult): string {
    return result.segments
      .map(segment => segment.text)
      .join('\n\n');
  }

  // 导出为SRT字幕格式
  public static exportAsSRT(result: TranscriptionResult): string {
    return result.segments
      .map((segment, index) => {
        const startTime = this.formatSRTTime(segment.start);
        const endTime = this.formatSRTTime(segment.end);
        
        return [
          index + 1,
          `${startTime} --> ${endTime}`,
          segment.text,
          ''
        ].join('\n');
      })
      .join('\n');
  }

  // 导出为JSON格式
  public static exportAsJSON(result: TranscriptionResult): string {
    return JSON.stringify(result, null, 2);
  }

  // 格式化SRT时间码 (HH:MM:SS,mmm)
  private static formatSRTTime(seconds: number): string {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    const milliseconds = Math.floor((seconds % 1) * 1000);

    return [
      hours.toString().padStart(2, '0'),
      minutes.toString().padStart(2, '0'),
      secs.toString().padStart(2, '0')
    ].join(':') + ',' + milliseconds.toString().padStart(3, '0');
  }

  // 格式化时间显示 (MM:SS)
  public static formatTime(seconds: number): string {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  }

  // 下载文件
  public static downloadFile(content: string, filename: string, mimeType: string): void {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.style.display = 'none';
    
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    
    // 清理URL对象
    setTimeout(() => URL.revokeObjectURL(url), 100);
  }

  // 导出并下载TXT文件
  public static downloadTXT(result: TranscriptionResult, baseFilename: string): void {
    const content = this.exportAsTXT(result);
    const filename = `${baseFilename}.txt`;
    this.downloadFile(content, filename, 'text/plain;charset=utf-8');
  }

  // 导出并下载SRT文件
  public static downloadSRT(result: TranscriptionResult, baseFilename: string): void {
    const content = this.exportAsSRT(result);
    const filename = `${baseFilename}.srt`;
    this.downloadFile(content, filename, 'text/plain;charset=utf-8');
  }

  // 导出并下载JSON文件
  public static downloadJSON(result: TranscriptionResult, baseFilename: string): void {
    const content = this.exportAsJSON(result);
    const filename = `${baseFilename}.json`;
    this.downloadFile(content, filename, 'application/json;charset=utf-8');
  }

  // 获取不带扩展名的文件名
  public static getBaseFilename(filename: string): string {
    const lastDotIndex = filename.lastIndexOf('.');
    return lastDotIndex !== -1 ? filename.substring(0, lastDotIndex) : filename;
  }

  // 复制文本到剪贴板
  public static async copyToClipboard(text: string): Promise<boolean> {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      } else {
        // 降级方案
        const textArea = document.createElement('textarea');
        textArea.value = text;
        textArea.style.position = 'fixed';
        textArea.style.left = '-999999px';
        textArea.style.top = '-999999px';
        document.body.appendChild(textArea);
        textArea.focus();
        textArea.select();
        const result = document.execCommand('copy');
        textArea.remove();
        return result;
      }
    } catch (error) {
      console.error('Failed to copy to clipboard:', error);
      return false;
    }
  }

  // 格式化文件大小
  public static formatFileSize(bytes: number): string {
    if (bytes === 0) return '0 B';
    
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  }
}





