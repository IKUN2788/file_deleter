#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
递归文件删除工具
支持拖拽目录，递归删除文件，可选删除子目录
"""

import sys
import os
import shutil
from pathlib import Path
from PyQt5.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, 
                             QWidget, QLabel, QCheckBox, QPushButton, QTextEdit, 
                             QProgressBar, QMessageBox, QFrame)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QMimeData
from PyQt5.QtGui import QFont, QPalette, QColor, QDragEnterEvent, QDropEvent


class FileDeleterThread(QThread):
    """文件删除线程"""
    progress_updated = pyqtSignal(int, int)  # 当前进度, 总数
    log_updated = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # 成功状态, 消息
    
    def __init__(self, directory_path, delete_subdirs=False):
        super().__init__()
        self.directory_path = directory_path
        self.delete_subdirs = delete_subdirs
        self.is_cancelled = False
        
    def cancel(self):
        """取消删除操作"""
        self.is_cancelled = True
        
    def run(self):
        """执行删除操作"""
        try:
            deleted_count = 0
            total_files = self.count_files()
            
            if total_files == 0:
                self.finished_signal.emit(True, "目录中没有找到文件")
                return
                
            self.log_updated.emit(f"开始删除操作，共找到 {total_files} 个文件")
            
            for root, dirs, files in os.walk(self.directory_path, topdown=False):
                if self.is_cancelled:
                    self.finished_signal.emit(False, "操作已取消")
                    return
                    
                # 删除文件
                for file in files:
                    if self.is_cancelled:
                        break
                        
                    file_path = os.path.join(root, file)
                    try:
                        os.remove(file_path)
                        deleted_count += 1
                        self.log_updated.emit(f"已删除文件: {file_path}")
                        self.progress_updated.emit(deleted_count, total_files)
                    except Exception as e:
                        self.log_updated.emit(f"删除文件失败 {file_path}: {str(e)}")
                
                # 如果选择删除子目录，删除空目录
                if self.delete_subdirs and root != self.directory_path:
                    try:
                        if not os.listdir(root):  # 目录为空
                            os.rmdir(root)
                            self.log_updated.emit(f"已删除空目录: {root}")
                    except Exception as e:
                        self.log_updated.emit(f"删除目录失败 {root}: {str(e)}")
            
            self.finished_signal.emit(True, f"删除完成！共删除 {deleted_count} 个文件")
            
        except Exception as e:
            self.finished_signal.emit(False, f"删除过程中发生错误: {str(e)}")
    
    def count_files(self):
        """统计文件总数"""
        count = 0
        try:
            for root, dirs, files in os.walk(self.directory_path):
                count += len(files)
        except Exception:
            pass
        return count


class DropArea(QFrame):
    """拖拽区域组件"""
    directory_dropped = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setFrameStyle(QFrame.StyledPanel)
        self.setStyleSheet("""
            QFrame {
                border: 2px dashed #aaa;
                border-radius: 10px;
                background-color: #f9f9f9;
                min-height: 150px;
            }
            QFrame:hover {
                border-color: #0078d4;
                background-color: #f0f8ff;
            }
        """)
        
        layout = QVBoxLayout()
        self.label = QLabel("拖拽目录到此处\n或点击选择目录")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setFont(QFont("Microsoft YaHei", 12))
        self.label.setStyleSheet("color: #666; border: none;")
        layout.addWidget(self.label)
        self.setLayout(layout)
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        """拖拽进入事件"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet("""
                QFrame {
                    border: 2px dashed #0078d4;
                    border-radius: 10px;
                    background-color: #e6f3ff;
                    min-height: 150px;
                }
            """)
    
    def dragLeaveEvent(self, event):
        """拖拽离开事件"""
        self.setStyleSheet("""
            QFrame {
                border: 2px dashed #aaa;
                border-radius: 10px;
                background-color: #f9f9f9;
                min-height: 150px;
            }
            QFrame:hover {
                border-color: #0078d4;
                background-color: #f0f8ff;
            }
        """)
    
    def dropEvent(self, event: QDropEvent):
        """拖拽放下事件"""
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if os.path.isdir(file_path):
                self.directory_dropped.emit(file_path)
                self.label.setText(f"已选择目录:\n{file_path}")
            else:
                QMessageBox.warning(self, "警告", "请拖拽一个目录，不是文件！")
        
        self.dragLeaveEvent(event)


class FileDeleterApp(QMainWindow):
    """主应用程序窗口"""
    
    def __init__(self):
        super().__init__()
        self.selected_directory = None
        self.deleter_thread = None
        self.init_ui()
        
    def init_ui(self):
        """初始化用户界面"""
        self.setWindowTitle("递归文件删除工具")
        self.setGeometry(300, 300, 600, 500)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #ffffff;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
            QCheckBox {
                font-size: 12px;
                spacing: 8px;
            }
            QTextEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 8px;
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 10px;
            }
            QProgressBar {
                border: 1px solid #ddd;
                border-radius: 4px;
                text-align: center;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background-color: #0078d4;
                border-radius: 3px;
            }
        """)
        
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # 标题
        title_label = QLabel("递归文件删除工具")
        title_label.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("color: #333; margin-bottom: 10px;")
        main_layout.addWidget(title_label)
        
        # 拖拽区域
        self.drop_area = DropArea()
        self.drop_area.directory_dropped.connect(self.on_directory_selected)
        main_layout.addWidget(self.drop_area)
        
        # 选项区域
        options_layout = QHBoxLayout()
        self.delete_subdirs_checkbox = QCheckBox("同时删除空的子目录")
        self.delete_subdirs_checkbox.setToolTip("勾选此项将在删除文件后，同时删除变为空的子目录")
        options_layout.addWidget(self.delete_subdirs_checkbox)
        options_layout.addStretch()
        main_layout.addLayout(options_layout)
        
        # 按钮区域
        button_layout = QHBoxLayout()
        self.select_button = QPushButton("选择目录")
        self.select_button.clicked.connect(self.select_directory)
        
        self.delete_button = QPushButton("开始删除")
        self.delete_button.clicked.connect(self.start_deletion)
        self.delete_button.setEnabled(False)
        
        self.cancel_button = QPushButton("取消操作")
        self.cancel_button.clicked.connect(self.cancel_deletion)
        self.cancel_button.setEnabled(False)
        
        button_layout.addWidget(self.select_button)
        button_layout.addWidget(self.delete_button)
        button_layout.addWidget(self.cancel_button)
        button_layout.addStretch()
        main_layout.addLayout(button_layout)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
        # 日志区域
        log_label = QLabel("操作日志:")
        log_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        main_layout.addWidget(log_label)
        
        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(150)
        self.log_text.setPlaceholderText("操作日志将在这里显示...")
        main_layout.addWidget(self.log_text)
        
    def select_directory(self):
        """选择目录"""
        from PyQt5.QtWidgets import QFileDialog
        directory = QFileDialog.getExistingDirectory(self, "选择要清理的目录")
        if directory:
            self.on_directory_selected(directory)
    
    def on_directory_selected(self, directory_path):
        """目录选择后的处理"""
        self.selected_directory = directory_path
        self.delete_button.setEnabled(True)
        self.log_text.append(f"已选择目录: {directory_path}")
        
        # 统计文件数量
        try:
            file_count = sum(len(files) for _, _, files in os.walk(directory_path))
            self.log_text.append(f"目录中共有 {file_count} 个文件")
        except Exception as e:
            self.log_text.append(f"统计文件时出错: {str(e)}")
    
    def start_deletion(self):
        """开始删除操作"""
        if not self.selected_directory:
            QMessageBox.warning(self, "警告", "请先选择一个目录！")
            return
        
        # 确认对话框
        reply = QMessageBox.question(
            self, 
            "确认删除", 
            f"确定要删除目录 '{self.selected_directory}' 中的所有文件吗？\n\n"
            f"删除子目录: {'是' if self.delete_subdirs_checkbox.isChecked() else '否'}\n\n"
            "此操作不可撤销！",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply != QMessageBox.Yes:
            return
        
        # 开始删除
        self.delete_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.select_button.setEnabled(False)
        self.delete_subdirs_checkbox.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # 创建并启动删除线程
        self.deleter_thread = FileDeleterThread(
            self.selected_directory, 
            self.delete_subdirs_checkbox.isChecked()
        )
        self.deleter_thread.progress_updated.connect(self.update_progress)
        self.deleter_thread.log_updated.connect(self.update_log)
        self.deleter_thread.finished_signal.connect(self.deletion_finished)
        self.deleter_thread.start()
    
    def cancel_deletion(self):
        """取消删除操作"""
        if self.deleter_thread and self.deleter_thread.isRunning():
            self.deleter_thread.cancel()
            self.log_text.append("正在取消操作...")
    
    def update_progress(self, current, total):
        """更新进度条"""
        if total > 0:
            progress = int((current / total) * 100)
            self.progress_bar.setValue(progress)
            self.progress_bar.setFormat(f"{current}/{total} ({progress}%)")
    
    def update_log(self, message):
        """更新日志"""
        self.log_text.append(message)
        # 自动滚动到底部
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def deletion_finished(self, success, message):
        """删除完成"""
        self.delete_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.select_button.setEnabled(True)
        self.delete_subdirs_checkbox.setEnabled(True)
        self.progress_bar.setVisible(False)
        
        self.log_text.append(f"\n{'='*50}")
        self.log_text.append(message)
        self.log_text.append(f"{'='*50}\n")
        
        if success:
            QMessageBox.information(self, "完成", message)
        else:
            QMessageBox.warning(self, "错误", message)
        
        # 清理线程
        if self.deleter_thread:
            self.deleter_thread.deleteLater()
            self.deleter_thread = None


def main():
    """主函数"""
    app = QApplication(sys.argv)
    app.setApplicationName("递归文件删除工具")
    app.setApplicationVersion("1.0")
    
    # 设置应用程序图标和样式
    app.setStyle('Fusion')
    
    window = FileDeleterApp()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()