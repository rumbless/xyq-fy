import sys
import os
import pyautogui
import cv2
import numpy as np
import time
from PIL import ImageGrab
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QLabel, QFileDialog, QMessageBox, QGroupBox,
                             QListWidget, QTextEdit)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QRect
from PyQt5.QtGui import QPixmap, QImage, QIcon, QPainter, QPen, QBrush, QColor


class CaptureAreaWindow(QWidget):
    """截取屏幕区域的窗口"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.setWindowTitle("选择区域 - 拖动鼠标选择区域，按ESC取消")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background:transparent;")
        self.setCursor(Qt.CrossCursor)

        # 全屏显示
        screen_geometry = QApplication.desktop().availableGeometry()
        self.setGeometry(screen_geometry)

        self.start_point = None
        self.end_point = None
        self.selected_rect = None

    def paintEvent(self, event):
        """绘制半透明覆盖层和选择区域"""
        if self.selected_rect:
            painter = QPainter(self)
            painter.setPen(QPen(Qt.red, 2))
            painter.setBrush(QBrush(QColor(255, 0, 0, 50)))
            painter.drawRect(self.selected_rect)

            # 绘制半透明覆盖层
            painter.setBrush(QBrush(QColor(0, 0, 0, 100)))
            painter.setPen(Qt.NoPen)

            # 绘制四个矩形区域（选择区域之外的区域）
            screen_rect = self.rect()
            if self.selected_rect:
                # 上方区域
                painter.drawRect(0, 0, screen_rect.width(), self.selected_rect.top())
                # 下方区域
                painter.drawRect(0, self.selected_rect.bottom(),
                                 screen_rect.width(), screen_rect.height() - self.selected_rect.bottom())
                # 左侧区域
                painter.drawRect(0, self.selected_rect.top(),
                                 self.selected_rect.left(), self.selected_rect.height())
                # 右侧区域
                painter.drawRect(self.selected_rect.right(), self.selected_rect.top(),
                                 screen_rect.width() - self.selected_rect.right(), self.selected_rect.height())

    def mousePressEvent(self, event):
        """鼠标按下事件"""
        if event.button() == Qt.LeftButton:
            self.start_point = event.pos()
            self.selected_rect = QRect(self.start_point, self.start_point)
            self.update()

    def mouseMoveEvent(self, event):
        """鼠标移动事件"""
        if self.start_point:
            self.end_point = event.pos()
            self.selected_rect = QRect(self.start_point, self.end_point).normalized()
            self.update()

    def mouseReleaseEvent(self, event):
        """鼠标释放事件"""
        if event.button() == Qt.LeftButton and self.start_point and self.end_point:
            self.parent.set_detection_region(
                self.selected_rect.x(),
                self.selected_rect.y(),
                self.selected_rect.width(),
                self.selected_rect.height()
            )
            self.close()

    def keyPressEvent(self, event):
        """按键事件"""
        if event.key() == Qt.Key_Escape:
            self.close()


class DetectionThread(QThread):
    """检测线程"""
    detection_result = pyqtSignal(str, bool)  # 信号：检测结果（模板名，是否找到）

    def __init__(self, selector, template_name, interval=1.0):
        super().__init__()
        self.selector = selector
        self.template_name = template_name
        self.interval = interval
        self.is_running = True

    def run(self):
        """运行检测"""
        while self.is_running:
            result = self.selector.auto_click_option(self.template_name)
            self.detection_result.emit(self.template_name, result)
            time.sleep(self.interval)

    def stop(self):
        """停止检测"""
        self.is_running = False


class GameAutoSelector:
    """游戏自动选择器"""

    def __init__(self):
        self.screen_region = None
        self.templates = {}
        self.threshold = 0.8
        self.check_interval = 1.0

    def load_template(self, name, image_path):
        """加载模板图像"""
        try:
            self.templates[name] = cv2.imread(image_path, 0)
            if self.templates[name] is None:
                return False, f"无法加载图像: {image_path}"
            return True, f"模板加载成功: {name}"
        except Exception as e:
            return False, f"加载模板时出错: {str(e)}"

    def capture_screen(self):
        """捕获屏幕截图"""
        if self.screen_region:
            screenshot = ImageGrab.grab(bbox=(
                self.screen_region[0],
                self.screen_region[1],
                self.screen_region[0] + self.screen_region[2],
                self.screen_region[1] + self.screen_region[3]
            ))
        else:
            screenshot = ImageGrab.grab()
        return cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2GRAY)

    def find_template(self, template_name):
        """在屏幕中查找模板"""
        if template_name not in self.templates:
            return None

        screen = self.capture_screen()
        template = self.templates[template_name]

        # 进行模板匹配
        result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

        # 如果匹配度高于阈值，返回位置
        if max_val >= self.threshold:
            h, w = template.shape
            center_x = max_loc[0] + w // 2
            center_y = max_loc[1] + h // 2

            # 如果设置了检测区域，调整坐标到全屏幕
            if self.screen_region:
                center_x += self.screen_region[0]
                center_y += self.screen_region[1]

            return center_x, center_y, max_val

        return None

    def auto_click_option(self, template_name):
        """自动查找并点击选项"""
        position = self.find_template(template_name)
        if position:
            x, y, confidence = position
            print(f"找到选项 {template_name}, 置信度: {confidence:.2f}, 点击位置: ({x}, {y})")
            # 移动鼠标并点击
            pyautogui.moveTo(x, y, duration=0.2)
            pyautogui.click()
            return True
        return False

    def set_region(self, x, y, width, height):
        """设置屏幕截图区域"""
        self.screen_region = (x, y, width, height)
        return f"设置检测区域: X={x}, Y={y}, 宽度={width}, 高度={height}"


class AutoClickerGUI(QMainWindow):
    """自动点击器GUI"""

    def __init__(self):
        super().__init__()
        self.selector = GameAutoSelector()
        self.detection_thread = None
        self.current_template = None
        self.is_detecting = False

        self.initUI()

    def initUI(self):
        """初始化UI"""
        self.setWindowTitle('游戏自动点击工具')
        self.setGeometry(100, 100, 600, 500)

        # 主布局
        main_widget = QWidget()
        main_layout = QVBoxLayout()
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)

        # 模板管理组
        template_group = QGroupBox("模板管理")
        template_layout = QVBoxLayout()
        template_group.setLayout(template_layout)

        # 模板列表
        self.template_list = QListWidget()
        template_layout.addWidget(QLabel("已加载的模板:"))
        template_layout.addWidget(self.template_list)

        # 模板操作按钮
        template_btn_layout = QHBoxLayout()
        self.upload_btn = QPushButton("上传模板")
        self.upload_btn.clicked.connect(self.upload_template)
        template_btn_layout.addWidget(self.upload_btn)

        self.remove_btn = QPushButton("移除模板")
        self.remove_btn.clicked.connect(self.remove_template)
        template_btn_layout.addWidget(self.remove_btn)

        template_layout.addLayout(template_btn_layout)

        # 区域选择组
        region_group = QGroupBox("检测区域设置")
        region_layout = QVBoxLayout()
        region_group.setLayout(region_layout)

        self.region_btn = QPushButton("选择检测区域")
        self.region_btn.clicked.connect(self.capture_region)
        region_layout.addWidget(self.region_btn)

        self.clear_region_btn = QPushButton("清除区域设置")
        self.clear_region_btn.clicked.connect(self.clear_region)
        region_layout.addWidget(self.clear_region_btn)

        # 控制组
        control_group = QGroupBox("控制")
        control_layout = QVBoxLayout()
        control_group.setLayout(control_layout)

        self.start_btn = QPushButton("开始检测")
        self.start_btn.clicked.connect(self.toggle_detection)
        self.start_btn.setEnabled(False)
        control_layout.addWidget(self.start_btn)

        # 状态显示
        self.status_display = QTextEdit()
        self.status_display.setMaximumHeight(100)
        self.status_display.setReadOnly(True)

        # 添加到主布局
        main_layout.addWidget(template_group)
        main_layout.addWidget(region_group)
        main_layout.addWidget(control_group)
        main_layout.addWidget(QLabel("状态日志:"))
        main_layout.addWidget(self.status_display)

        # 更新按钮状态
        self.update_button_state()

    def log_message(self, message):
        """记录消息到状态显示"""
        timestamp = time.strftime("%H:%M:%S")
        self.status_display.append(f"[{timestamp}] {message}")

    def update_button_state(self):
        """更新按钮状态"""
        has_templates = self.template_list.count() > 0
        self.start_btn.setEnabled(has_templates)

        if self.is_detecting:
            self.start_btn.setText("停止检测")
            self.start_btn.setStyleSheet("background-color: #ff4444; color: white;")
        else:
            self.start_btn.setText("开始检测")
            self.start_btn.setStyleSheet("")

    def upload_template(self):
        """上传模板图像"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择模板图像", "", "图像文件 (*.png *.jpg *.bmp)"
        )

        if file_path:
            # 获取文件名作为模板名
            template_name = os.path.splitext(os.path.basename(file_path))[0]

            # 加载模板
            success, message = self.selector.load_template(template_name, file_path)
            self.log_message(message)

            if success:
                # 添加到列表
                self.template_list.addItem(template_name)
                self.update_button_state()

    def remove_template(self):
        """移除选中的模板"""
        current_item = self.template_list.currentItem()
        if current_item:
            template_name = current_item.text()
            if template_name in self.selector.templates:
                del self.selector.templates[template_name]
                self.template_list.takeItem(self.template_list.row(current_item))
                self.log_message(f"已移除模板: {template_name}")
                self.update_button_state()

    def capture_region(self):
        """截取屏幕区域"""
        self.log_message("请拖动鼠标选择检测区域 (按ESC取消)")
        self.capture_window = CaptureAreaWindow(self)
        self.capture_window.show()

    def set_detection_region(self, x, y, width, height):
        """设置检测区域"""
        message = self.selector.set_region(x, y, width, height)
        self.log_message(message)

    def clear_region(self):
        """清除区域设置"""
        self.selector.screen_region = None
        self.log_message("已清除检测区域设置")

    def toggle_detection(self):
        """切换检测状态"""
        if self.is_detecting:
            self.stop_detection()
        else:
            self.start_detection()

    def start_detection(self):
        """开始检测"""
        if self.template_list.count() == 0:
            QMessageBox.warning(self, "警告", "请先上传至少一个模板")
            return

        self.is_detecting = True
        self.update_button_state()
        self.log_message("开始检测...")

        # 获取当前选中的模板
        current_item = self.template_list.currentItem()
        if current_item:
            self.current_template = current_item.text()
        else:
            # 如果没有选中任何模板，使用第一个模板
            self.template_list.setCurrentRow(0)
            self.current_template = self.template_list.item(0).text()

        # 创建并启动检测线程
        self.detection_thread = DetectionThread(
            self.selector, self.current_template, self.selector.check_interval
        )
        self.detection_thread.detection_result.connect(self.handle_detection_result)
        self.detection_thread.start()

    def stop_detection(self):
        """停止检测"""
        self.is_detecting = False
        self.update_button_state()
        self.log_message("停止检测")

        if self.detection_thread:
            self.detection_thread.stop()
            self.detection_thread.wait()
            self.detection_thread = None

    def handle_detection_result(self, template_name, found):
        """处理检测结果"""
        if found:
            self.log_message(f"已找到并点击: {template_name}")
        # 如果没有找到，可以不记录日志以避免过于频繁的日志输出

    def closeEvent(self, event):
        """关闭事件"""
        if self.is_detecting:
            self.stop_detection()
        event.accept()


def main():
    """主函数"""
    app = QApplication(sys.argv)
    window = AutoClickerGUI()
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
