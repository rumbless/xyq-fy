import pyautogui
import cv2
import numpy as np
import time
from PIL import ImageGrab


class GameAutoSelector:
    def __init__(self):
        # 设置屏幕截图区域（如果游戏不在全屏模式，可以指定区域提高效率）
        self.screen_region = None
        # 存储需要识别的选项模板
        self.templates = {}
        # 匹配阈值
        self.threshold = 0.8
        # 检查间隔（秒）
        self.check_interval = 1.0

    def load_template(self, name, image_path):
        """加载选项模板图像"""
        self.templates[name] = cv2.imread(image_path, 0)  # 以灰度模式读取
        if self.templates[name] is None:
            print(f"错误: 无法加载模板图像 {image_path}")
            return False
        print(f"已加载模板: {name}")
        return True

    def capture_screen(self):
        """捕获屏幕截图"""
        if self.screen_region:
            screenshot = ImageGrab.grab(bbox=self.screen_region)
        else:
            screenshot = ImageGrab.grab()
        return cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2GRAY)

    def find_template(self, template_name):
        """在屏幕中查找模板"""
        if template_name not in self.templates:
            print(f"错误: 模板 {template_name} 未加载")
            return None

        screen = self.capture_screen()
        template = self.templates[template_name]

        # 进行模板匹配
        result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

        # 如果匹配度高于阈值，返回位置
        if max_val >= self.threshold:
            # 计算中心点坐标
            h, w = template.shape
            center_x = max_loc[0] + w // 2
            center_y = max_loc[1] + h // 2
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
        else:
            print(f"未找到选项: {template_name}")
            return False

    def run_detection(self, template_name):
        """持续运行检测，直到找到选项并点击"""
        print(f"开始检测选项: {template_name}")
        print("按Ctrl+C停止程序")

        try:
            while True:
                if self.auto_click_option(template_name):
                    break
                time.sleep(self.check_interval)
        except KeyboardInterrupt:
            print("程序已停止")

    def set_region(self, x1, y1, x2, y2):
        """设置屏幕截图区域"""
        self.screen_region = (x1, y1, x2, y2)
        print(f"设置检测区域: {self.screen_region}")


# 使用示例
if __name__ == "__main__":
    selector = GameAutoSelector()

    # 设置检测区域（可选，如果游戏窗口在特定位置，可以提高效率）
    # selector.set_region(100, 100, 800, 600)

    # 加载选项模板图像（需要提前截取游戏中的选项图片）
    selector.load_template("少说废话，开打", "1.png")
    # selector.load_template("option_1", "option_1.png")

    # 开始检测并点击"开始游戏"按钮
    selector.run_detection("少说废话，开打")

    # 等待一会儿，然后检测下一个选项
    # time.sleep(2)
    # selector.run_detection("option_1")
