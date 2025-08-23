// 历史记录管理
import type { TranscriptionResult, TranscriptionSegment } from './api';

export interface HistoryRecord {
  id: string;
  timestamp: number;
  filename: string;
  fileSize: number;
  provider: string;
  language: string;
  diarization: boolean;
  segmentCount: number;
  duration?: number;
  preview: string; // 前几句的预览文本
  fullResult: TranscriptionResult;
}

const HISTORY_KEY = 'videototext_history';
const MAX_HISTORY_RECORDS = 20;

export class HistoryManager {
  private records: HistoryRecord[] = [];

  constructor() {
    this.loadHistory();
  }

  private loadHistory(): void {
    try {
      const stored = localStorage.getItem(HISTORY_KEY);
      if (stored) {
        this.records = JSON.parse(stored);
      }
    } catch (error) {
      console.warn('Failed to load history from localStorage:', error);
      this.records = [];
    }
  }

  private saveHistory(): void {
    try {
      // 只保留最近的记录
      const recordsToSave = this.records.slice(0, MAX_HISTORY_RECORDS);
      localStorage.setItem(HISTORY_KEY, JSON.stringify(recordsToSave));
    } catch (error) {
      console.error('Failed to save history to localStorage:', error);
    }
  }

  public addRecord(
    filename: string,
    fileSize: number,
    result: TranscriptionResult
  ): string {
    const id = Date.now().toString();
    const preview = this.generatePreview(result.segments);
    const duration = this.calculateDuration(result.segments);

    const record: HistoryRecord = {
      id,
      timestamp: Date.now(),
      filename,
      fileSize,
      provider: result.meta.provider,
      language: result.meta.language,
      diarization: result.meta.diarization,
      segmentCount: result.segments.length,
      duration,
      preview,
      fullResult: result,
    };

    // 添加到开头
    this.records.unshift(record);
    this.saveHistory();

    return id;
  }

  public getRecords(): HistoryRecord[] {
    return [...this.records];
  }

  public getRecord(id: string): HistoryRecord | null {
    return this.records.find(record => record.id === id) || null;
  }

  public deleteRecord(id: string): boolean {
    const index = this.records.findIndex(record => record.id === id);
    if (index !== -1) {
      this.records.splice(index, 1);
      this.saveHistory();
      return true;
    }
    return false;
  }

  public clearHistory(): void {
    this.records = [];
    this.saveHistory();
  }

  private generatePreview(segments: TranscriptionSegment[]): string {
    const previewSegments = segments.slice(0, 3);
    const previewText = previewSegments.map(seg => seg.text).join(' ');
    return previewText.length > 100 
      ? previewText.substring(0, 100) + '...'
      : previewText;
  }

  private calculateDuration(segments: TranscriptionSegment[]): number | undefined {
    if (segments.length === 0) return undefined;
    const lastSegment = segments[segments.length - 1];
    return lastSegment.end;
  }

  // 搜索历史记录
  public searchRecords(query: string): HistoryRecord[] {
    const lowerQuery = query.toLowerCase();
    return this.records.filter(record => 
      record.filename.toLowerCase().includes(lowerQuery) ||
      record.preview.toLowerCase().includes(lowerQuery) ||
      record.provider.toLowerCase().includes(lowerQuery)
    );
  }

  // 按日期分组
  public getRecordsByDate(): { [date: string]: HistoryRecord[] } {
    const grouped: { [date: string]: HistoryRecord[] } = {};
    
    this.records.forEach(record => {
      const date = new Date(record.timestamp).toDateString();
      if (!grouped[date]) {
        grouped[date] = [];
      }
      grouped[date].push(record);
    });

    return grouped;
  }
}

// 全局历史管理实例
export const historyManager = new HistoryManager();





