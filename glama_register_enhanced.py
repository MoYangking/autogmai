
import os
import re
import sys
import time
import random
import queue
import threading
import requests
import json
import pickle
from faker import Faker
from platform import platform
from DrissionPage import ChromiumOptions, Chromium

# 可选导入 EmailServer，避免在 Windows 系统上的兼容性问题
try:
    from helper.email import EmailServer
except ImportError:
    EmailServer = None
    print("Warning: EmailServer not available. Some features may be limited.")

enable_register_log = True
enable_headless = os.getenv('ENABLE_HEADLESS', 'false').lower() == 'true'


class GlamaRegisterEnhanced:
    """
    增强版 Glama.ai 注册机
    集成了 Cursor 注册机的人机验证绕过技术
    """
    GLAMA_SIGNUP_URL = "https://glama.ai/sign-up"

    def __init__(self, browser: Chromium = None):
        if browser is None:
            # 如果没有提供浏览器实例，则创建一个带有反检测配置的实例
            self.browser = self._create_enhanced_browser()
            self.browser_owned = True
        else:
            self.browser = browser
            self.browser_owned = False

        self.thread_id = threading.current_thread().ident
        self.retry_times = 5
        self.temp_email_address = "moyang303@mailto.plus"
        self.session = requests.Session()

    def _create_enhanced_browser(self):
        """
        创建带有反检测配置的浏览器实例
        集成 Cursor 注册机的配置技术
        """
        options = ChromiumOptions()
        options.auto_port()
        options.new_env()

        # 添加 turnstilePatch 扩展
        turnstile_patch_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "turnstilePatch"))
        if os.path.exists(turnstile_patch_path):
            options.add_extension(turnstile_patch_path)
            if enable_register_log:
                print(f"[GlamaRegister] 已加载 turnstilePatch 扩展: {turnstile_patch_path}")
        else:
            print(f"[GlamaRegister] 警告: turnstilePatch 扩展未找到: {turnstile_patch_path}")

        # 检测运行平台
        current_platform = platform().lower()
        
        # Linux环境下的特殊配置（GitHub Actions, Docker等）
        if 'linux' in current_platform:
            # 必需的Linux参数
            options.set_argument('--no-sandbox')  # 禁用沙箱模式
            options.set_argument('--disable-dev-shm-usage')  # 解决共享内存不足的问题
            options.set_argument('--disable-gpu')  # 禁用GPU加速
            options.set_argument('--disable-software-rasterizer')
            options.set_argument('--disable-setuid-sandbox')
            
            # 添加更多稳定性参数
            options.set_argument('--disable-blink-features=AutomationControlled')
            options.set_argument('--disable-features=VizDisplayCompositor')
            options.set_argument('--disable-web-security')
            options.set_argument('--allow-running-insecure-content')
            
            if enable_register_log:
                print(f"[GlamaRegister] Linux环境配置已启用")

        # 如果启用无头模式，配置 User-Agent 伪装
        if enable_headless:
            # 使用新的headless模式语法
            options.set_argument('--headless=new')  # Chrome 109+ 的新无头模式
            
            # 设置窗口大小
            options.set_argument('--window-size=1920,1080')
            
            # 根据平台设置User-Agent
            if 'linux' in current_platform:
                platformIdentifier = "X11; Linux x86_64"
            elif platform() == "darwin":
                platformIdentifier = "Macintosh; Intel Mac OS X 10_15_7"
            elif platform() == "win32":
                platformIdentifier = "Windows NT 10.0; Win64; x64"
            else:
                platformIdentifier = "X11; Linux x86_64"  # 默认值

            # 请根据您的 Chrome 版本调整
            chrome_version = "130.0.0.0"
            user_agent = f"Mozilla/5.0 ({platformIdentifier}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome_version} Safari/537.36"
            options.set_user_agent(user_agent)

            if enable_register_log:
                print(f"[GlamaRegister] 无头模式已启用，User-Agent: {user_agent}")

        # 尝试创建浏览器实例，如果失败则添加更多参数
        try:
            return Chromium(options)
        except Exception as e:
            if enable_register_log:
                print(f"[GlamaRegister] 首次创建浏览器失败: {e}")
                print(f"[GlamaRegister] 尝试使用更多兼容性参数...")
            
            # 添加更多兼容性参数
            options.set_argument('--remote-debugging-port=0')  # 自动选择端口
            options.set_argument('--disable-background-timer-throttling')
            options.set_argument('--disable-backgrounding-occluded-windows')
            options.set_argument('--disable-renderer-backgrounding')
            
            # 再次尝试
            return Chromium(options)

    def sign_up(self, name, email):
        """
        在 Glama.ai 注册账户
        集成了增强的人机验证绕过技术

        Args:
            name (str): 用户名
            email (str): 邮箱地址

        Returns:
            tuple: (tab, success) - 浏览器标签页对象和注册是否成功
        """
        tab = self.browser.new_tab(self.GLAMA_SIGNUP_URL)

        # 等待页面加载
        tab.wait.load_start()
        tab.wait(2, 3)

        # 一次性查找所有需要的控件
        elements = self._find_all_elements(tab)
        if not elements:
            print(f"[GlamaRegister][{self.thread_id}] 无法找到必要的页面元素")
            return tab, False

        name_input = elements['name_input']
        email_input = elements['email_input']
        submit_button = elements['submit_button']

        # 输入名字
        if not self._input_field(name_input, name, "名字"):
            return tab, False

        # 输入邮箱
        if not self._input_field(email_input, email, "邮箱"):
            return tab, False

        # 检查提交按钮状态并等待其变为可用
        # 注意：disabled 属性的存在本身就表示禁用，不管值是什么
        if submit_button and submit_button.attr("disabled") is not None:
            # 只有当按钮被禁用时才处理 Turnstile 验证
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 检测到提交按钮被禁用（disabled={submit_button.attr('disabled')}），开始处理人机验证")
            self._enhanced_turnstile_handler(tab)
            
            # 等待按钮状态变化
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 等待提交按钮变为可用状态...")
            
            # 最多等待10秒，检查按钮是否变为可用
            button_enabled = False
            for i in range(20):  # 20次 * 0.5秒 = 10秒
                # 重新获取提交按钮
                submit_button = self._find_submit_button(tab)
                if submit_button and submit_button.attr("disabled") is None:
                    button_enabled = True
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] ✅ 提交按钮已变为可用状态！(disabled属性已移除)")
                    break
                if enable_register_log and i % 4 == 0:  # 每2秒输出一次状态
                    print(f"[GlamaRegister][{self.thread_id}] 等待中... 按钮状态: disabled={submit_button.attr('disabled')}")
                time.sleep(0.5)
            
            if not button_enabled:
                print(f"[GlamaRegister][{self.thread_id}] ❌ 等待超时，提交按钮仍然被禁用")
                return tab, False
        else:
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 提交按钮已经可用，跳过人机验证")

        # 只有当按钮可用时才点击（disabled属性不存在）
        if submit_button and submit_button.attr("disabled") is None:
            if self._click_button(submit_button):
                # 等待页面跳转并处理OTP验证
                if self._handle_otp_verification(tab, email):
                    # 保存cookie
                    self._save_cookies(tab, email)
                    return tab, True
                else:
                    return tab, False
            else:
                return tab, False
        else:
            print(f"[GlamaRegister][{self.thread_id}] ❌ 提交按钮不可用，无法继续")
            return tab, False

    def _find_all_elements(self, tab):
        """
        一次性查找所有需要的页面元素
        
        Returns:
            dict: 包含所有找到的元素的字典
        """
        elements = {}
        
        if enable_register_log:
            print(f"[GlamaRegister][{self.thread_id}] 开始查找页面元素...")
        
        # 查找名字输入框
        name_selectors = [
            "xpath=//input[@name='name']",
            "xpath=//input[@autocomplete='name']",
            "xpath=//input[@placeholder='Frank Fiegel']",
            "xpath=//input[contains(@id, 'name')]"
        ]
        
        for selector in name_selectors:
            try:
                name_input = tab.ele(selector, timeout=2)
                if name_input:
                    elements['name_input'] = name_input
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 找到名字输入框")
                    break
            except:
                continue
        
        # 查找邮箱输入框
        email_selectors = [
            "xpath=//input[@name='email']",
            "xpath=//input[@type='email']",
            "xpath=//input[@autocomplete='email']",
            "xpath=//input[@placeholder='frank@glama.ai']",
            "xpath=//input[contains(@id, 'email')]"
        ]
        
        for selector in email_selectors:
            try:
                email_input = tab.ele(selector, timeout=2)
                if email_input:
                    elements['email_input'] = email_input
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 找到邮箱输入框")
                    break
            except:
                continue
        
        # 查找提交按钮
        submit_button = self._find_submit_button(tab)
        if submit_button:
            elements['submit_button'] = submit_button
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 找到提交按钮")
        
        # 检查是否找到所有必要元素
        required_elements = ['name_input', 'email_input', 'submit_button']
        for element in required_elements:
            if element not in elements:
                print(f"[GlamaRegister][{self.thread_id}] 未找到必要元素: {element}")
                return None
        
        if enable_register_log:
            print(f"[GlamaRegister][{self.thread_id}] 成功找到所有必要元素")
        
        return elements

    def _input_field(self, element, value, field_name):
        """
        通用的输入字段方法
        
        Args:
            element: 输入框元素
            value: 要输入的值
            field_name: 字段名称（用于日志）
            
        Returns:
            bool: 是否成功输入
        """
        try:
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 输入{field_name}: {value}")
            
            # 点击输入框，获取焦点
            element.click()
            
            # 清空并输入文本
            element.clear()
            element.input(value)
            
            # 验证输入是否成功
            if element.value == value:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] {field_name}输入成功")
                return True
            else:
                print(f"[GlamaRegister][{self.thread_id}] {field_name}输入验证失败")
                return False
                
        except Exception as e:
            print(f"[GlamaRegister][{self.thread_id}] 输入{field_name}时出错: {e}")
            return False

    def _click_button(self, button):
        """
        点击按钮的通用方法
        
        Args:
            button: 按钮元素
            
        Returns:
            bool: 是否成功点击
        """
        try:
            if not button:
                print(f"[GlamaRegister][{self.thread_id}] 按钮元素为空")
                return False
            
            # 再次检查按钮是否可用（双重检查）
            # 注意：disabled 属性存在就表示禁用，不管值是什么
            disabled_attr = button.attr("disabled")
            if disabled_attr is not None:
                print(f"[GlamaRegister][{self.thread_id}] ❌ 按钮仍然被禁用（disabled={disabled_attr}），无法点击")
                return False
            
            # 获取按钮文本和类名用于日志
            button_text = button.text.strip() if button.text else "未知"
            button_class = button.attr("class") if button.attr("class") else "无类名"
            
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 准备点击按钮: '{button_text}'")
                print(f"[GlamaRegister][{self.thread_id}] 按钮类名: {button_class}")
            
            # 点击按钮
            button.click()
            
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] ✅ 成功点击按钮")
            
            # 等待页面响应
            time.sleep(4)
            
            return True
            
        except Exception as e:
            print(f"[GlamaRegister][{self.thread_id}] 点击按钮时出错: {e}")
            return False

    def _get_element_center(self, element):
        """
        获取元素中心位置的兼容方法
        优先使用JavaScript方法获取精确坐标
        """
        try:
            if not element:
                return None, None

            # 方法1: 使用JavaScript获取精确坐标（最可靠）
            try:
                # 使用元素对象执行JavaScript获取坐标，先检查元素类型
                rect_result = element.run_js("""
                    if (this && typeof this.getBoundingClientRect === 'function') {
                        var rect = this.getBoundingClientRect();
                        return {
                            x: rect.left + rect.width / 2,
                            y: rect.top + rect.height / 2,
                            left: rect.left,
                            top: rect.top,
                            width: rect.width,
                            height: rect.height
                        };
                    } else {
                        return null;
                    }
                """)

                if rect_result and 'x' in rect_result and 'y' in rect_result:
                    if enable_register_log:
                        print(
                            f"[GlamaRegister][{self.thread_id}] JS方法获取坐标: ({rect_result['x']}, {rect_result['y']}) [位置: {rect_result['left']},{rect_result['top']} 尺寸: {rect_result['width']}x{rect_result['height']}]")
                    return rect_result['x'], rect_result['y']
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] JS方法失败: {e}")

            # 方法2: 尝试使用 DrissionPage 的内置方法
            try:
                if hasattr(element, 'click_point'):
                    x, y = element.click_point
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用click_point获取坐标: ({x}, {y})")
                    return x, y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] click_point方法失败: {e}")

            # 方法3: 尝试使用 rect 属性
            try:
                rect = element.rect
                if hasattr(rect, 'midpoint'):
                    x, y = rect.midpoint
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用rect.midpoint获取坐标: ({x}, {y})")
                    return x, y
                elif hasattr(rect, 'x') and hasattr(rect, 'y') and hasattr(rect, 'width') and hasattr(rect, 'height'):
                    center_x = rect.x + rect.width / 2
                    center_y = rect.y + rect.height / 2
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用rect属性计算中心: ({center_x}, {center_y})")
                    return center_x, center_y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] rect方法失败: {e}")

            # 方法4: 尝试使用字典方式访问rect
            try:
                rect = element.rect
                if hasattr(rect, '__getitem__'):
                    center_x = rect['x'] + rect['width'] / 2
                    center_y = rect['y'] + rect['height'] / 2
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用rect字典方式获取坐标: ({center_x}, {center_y})")
                    return center_x, center_y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] rect字典方法失败: {e}")

            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 所有坐标获取方法都失败，使用默认位置")
            return 400, 300  # 默认位置

        except Exception as e:
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 获取元素中心位置时出错: {e}")
            return 400, 300  # 默认位置

    def _get_shadow_element_position(self, tab, element):
        """
        专门获取 shadow DOM 中元素的位置
        使用元素自身的属性方法来获取坐标
        """
        try:
            if not element:
                return None, None

            # 方法1: 尝试使用元素的 rect 属性
            try:
                if hasattr(element, 'rect'):
                    rect = element.rect
                    if hasattr(rect, 'midpoint'):
                        x, y = rect.midpoint
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}] 使用 rect.midpoint 获取坐标: ({x}, {y})")
                        return x, y
                    elif hasattr(rect, 'x') and hasattr(rect, 'y') and hasattr(rect, 'width') and hasattr(rect,
                                                                                                          'height'):
                        x = rect.x + rect.width / 2
                        y = rect.y + rect.height / 2
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}] 使用 rect 属性计算中心点: ({x}, {y})")
                        return x, y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] rect 方法失败: {e}")

            # 方法2: 尝试使用元素的 location 和 size
            try:
                if hasattr(element, 'location') and hasattr(element, 'size'):
                    loc = element.location
                    size = element.size
                    x = loc['x'] + size['width'] / 2
                    y = loc['y'] + size['height'] / 2
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用 location+size 获取坐标: ({x}, {y})")
                    return x, y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] location+size 方法失败: {e}")

            # 方法3: 尝试使用 DrissionPage 的内置方法
            try:
                if hasattr(element, 'click_point'):
                    x, y = element.click_point
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用 click_point 获取坐标: ({x}, {y})")
                    return x, y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] click_point 方法失败: {e}")

            # 方法4: 使用简化的 JavaScript 方法（在元素自己的上下文中）
            try:
                # 不传递参数，直接在元素所在的上下文执行
                rect_info = element.run_js("return this.getBoundingClientRect();")
                if rect_info and 'left' in rect_info and 'top' in rect_info:
                    x = rect_info['left'] + rect_info['width'] / 2
                    y = rect_info['top'] + rect_info['height'] / 2
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用元素自身 JS 获取坐标: ({x}, {y})")
                    return x, y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 元素自身 JS 方法失败: {e}")

            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 所有坐标获取方法都失败")
            return None, None
                
        except Exception as e:
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 获取 shadow DOM 元素位置失败: {e}")
            return None, None

    def _get_checkbox_coordinates_in_shadow(self, tab, checkbox, iframe):
        """
        专门获取shadow DOM中复选框的坐标
        添加更多调试信息和备用方案
        """
        try:
            if not checkbox or not iframe:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 缺少必要元素: checkbox={checkbox is not None}, iframe={iframe is not None}")
                return None, None
            
            # 方法1: 直接使用DrissionPage的click_point（最可靠）
            try:
                if hasattr(checkbox, 'click_point'):
                    x, y = checkbox.click_point
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用click_point获取复选框坐标: ({x}, {y})")
                    return x, y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] click_point方法失败: {e}")
            
            # 方法2: 尝试使用rect属性，但要转换为绝对坐标
            try:
                if hasattr(checkbox, 'rect'):
                    rect = checkbox.rect
                    if hasattr(rect, 'midpoint'):
                        checkbox_x, checkbox_y = rect.midpoint
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}] 使用rect.midpoint获取iframe内坐标: ({checkbox_x}, {checkbox_y})")
                        
                        # 强制获取iframe的绝对位置进行坐标转换
                        try:
                            # 尝试多种方式获取iframe绝对位置
                            iframe_center_x, iframe_center_y = self._get_element_center(iframe)
                            if iframe_center_x is not None and iframe_center_y is not None:
                                # iframe中心位置，减去iframe宽度的一半，再加上复选框偏移
                                # 假设iframe宽度300px，复选框在左边27.8px处
                                absolute_x = iframe_center_x - 150 + checkbox_x  # iframe中心 - 半宽 + 复选框偏移
                                absolute_y = iframe_center_y - 32.5 + checkbox_y  # iframe中心 - 半高 + 复选框偏移
                                
                                if enable_register_log:
                                    print(f"[GlamaRegister][{self.thread_id}] iframe中心位置: ({iframe_center_x}, {iframe_center_y})")
                                    print(f"[GlamaRegister][{self.thread_id}] 转换后的页面绝对坐标: ({absolute_x}, {absolute_y})")
                                
                                return absolute_x, absolute_y
                        except Exception as e:
                            if enable_register_log:
                                print(f"[GlamaRegister][{self.thread_id}] iframe坐标转换失败: {e}")
                        
                        # 如果iframe坐标获取失败，使用最后获取到的Turnstile容器坐标作为基准
                        try:
                            # 通过页面JS查找最近的turnstile容器
                            result = tab.run_js("""
                                var turnstiles = document.querySelectorAll('[id*="cf-turnstile"], [class*="cf-turnstile"]');
                                if (turnstiles.length > 0) {
                                    var rect = turnstiles[0].getBoundingClientRect();
                                    return {
                                        left: rect.left,
                                        top: rect.top,
                                        width: rect.width,
                                        height: rect.height
                                    };
                                }
                                return null;
                            """)
                            
                            if result:
                                # 基于turnstile容器位置计算复选框绝对坐标
                                absolute_x = result['left'] + checkbox_x
                                absolute_y = result['top'] + checkbox_y
                                
                                if enable_register_log:
                                    print(f"[GlamaRegister][{self.thread_id}] 通过容器位置转换: 容器({result['left']}, {result['top']}) + 复选框偏移({checkbox_x}, {checkbox_y}) = ({absolute_x}, {absolute_y})")
                                
                                return absolute_x, absolute_y
                        except Exception as e:
                            if enable_register_log:
                                print(f"[GlamaRegister][{self.thread_id}] 容器坐标转换失败: {e}")
                        
                        # 如果所有转换都失败，记录警告但返回相对坐标（虽然可能无效）
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}] 警告：无法转换为绝对坐标，返回相对坐标: ({checkbox_x}, {checkbox_y})")
                        return checkbox_x, checkbox_y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] rect.midpoint方法失败: {e}")
            
            # 方法3: 使用iframe的坐标作为基准，按经验值偏移（最后的可靠方案）
            try:
                iframe_rect = self._get_element_center(iframe)
                if iframe_rect[0] is not None and iframe_rect[1] is not None:
                    # 复选框通常在iframe的左上角偏移处
                    checkbox_x = iframe_rect[0] - 120  # 向左偏移120px（iframe中心 - 半宽 + 复选框偏移）
                    checkbox_y = iframe_rect[1]       # 保持垂直居中
                    
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 基于iframe中心位置计算复选框坐标: ({checkbox_x}, {checkbox_y})")
                        print(f"[GlamaRegister][{self.thread_id}] iframe中心位置: ({iframe_rect[0]}, {iframe_rect[1]})")
                    
                    return checkbox_x, checkbox_y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] iframe坐标计算失败: {e}")
            
            # 方法4: 使用元素的位置属性
            try:
                if hasattr(checkbox, 'location') and hasattr(checkbox, 'size'):
                    loc = checkbox.location
                    size = checkbox.size
                    x = loc['x'] + size['width'] / 2
                    y = loc['y'] + size['height'] / 2
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 使用location+size获取坐标: ({x}, {y})")
                    return x, y
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] location+size方法失败: {e}")
            
            # 方法5: 最后的JavaScript尝试
            try:
                result = tab.run_js(f"""
                    // 尝试通过页面JS获取turnstile位置
                    var turnstiles = document.querySelectorAll('[id*="cf-turnstile"], [class*="cf-turnstile"]');
                    if (turnstiles.length > 0) {{
                        var rect = turnstiles[0].getBoundingClientRect();
                        return {{
                            x: rect.left + 20,  // 复选框大约在左边20px处
                            y: rect.top + rect.height / 2  // 垂直居中
                        }};
                    }}
                    return null;
                """)
                
                if result and 'x' in result and 'y' in result:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 通过页面JS获取turnstile坐标: ({result['x']}, {result['y']})")
                    return result['x'], result['y']
            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 页面JS方法失败: {e}")
            
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 所有复选框坐标获取方法都失败")
            return None, None
            
        except Exception as e:
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 获取复选框坐标失败: {e}")
            return None, None

    def _find_submit_button(self, tab):
        """
        查找提交按钮（排除第三方登录按钮）
        """
        try:
            # 查找正确的提交按钮
            submit_button = None

            # 查找所有提交按钮
            buttons = tab.eles("xpath=//button[@type='submit']")
            
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 找到 {len(buttons)} 个提交按钮")
            
            # 收集所有候选按钮
            candidates = []
            
            for i, button in enumerate(buttons):
                try:
                    button_text = button.text.strip() if button.text else ""
                    has_svg = button.ele("tag:svg") is not None
                    button_class = button.attr("class") if button.attr("class") else ""
                    button_title = button.attr("title") if button.attr("title") else ""
                    is_disabled = button.attr("disabled") is not None
                    
                    # 检查SVG的类型（如果有）
                    svg_name = None
                    if has_svg:
                        svg = button.ele("tag:svg")
                        if svg:
                            svg_name = svg.attr("name")
                    
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 按钮{i+1}: 文本='{button_text}', 包含SVG={has_svg}, SVG名称={svg_name}, disabled={is_disabled}, title='{button_title}'")
                    
                    # 第三方登录按钮通常有特定的SVG名称
                    third_party_svgs = ['google', 'github', 'discord', 'facebook', 'twitter', 'apple']
                    is_third_party = svg_name and svg_name.lower() in third_party_svgs
                    
                    # 第三方登录按钮通常有特定的类名
                    third_party_class_indicators = ['zlTvE', 'oauth', 'social']
                    has_third_party_class = any(indicator in button_class for indicator in third_party_class_indicators)
                    
                    if is_third_party or has_third_party_class:
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}] 跳过按钮{i+1}：第三方登录按钮（SVG: {svg_name}）")
                        continue
                    
                    # 查找包含 "Sign Up" 文本的按钮
                    if "Sign Up" in button_text:
                        candidates.append({
                            'button': button,
                            'index': i + 1,
                            'has_svg': has_svg,
                            'disabled': is_disabled,
                            'text': button_text
                        })
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}] 候选按钮{i+1}: Sign Up按钮")
                    
                except Exception as e:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 检查按钮{i+1}时出错: {e}")
                    continue

            # 从候选按钮中选择最合适的
            if candidates:
                # 优先选择没有SVG的按钮
                no_svg_candidates = [c for c in candidates if not c['has_svg']]
                if no_svg_candidates:
                    submit_button = no_svg_candidates[0]['button']
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] ✅ 选择了没有SVG的Sign Up按钮（按钮{no_svg_candidates[0]['index']}）")
                else:
                    # 如果所有候选按钮都有SVG，选择第一个
                    submit_button = candidates[0]['button']
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] ✅ 选择了第一个Sign Up按钮（按钮{candidates[0]['index']}）")

            # 方法2：如果没找到带 "Sign Up" 文本的按钮，查找没有第三方特征的按钮
            if not submit_button:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 使用备用方法查找按钮")
                
                for i, button in enumerate(buttons):
                    try:
                        button_class = button.attr("class") if button.attr("class") else ""
                        
                        # 检查是否有第三方登录的特征
                        svg = button.ele("tag:svg")
                        svg_name = svg.attr("name") if svg else None
                        
                        third_party_svgs = ['google', 'github', 'discord', 'facebook', 'twitter', 'apple']
                        is_third_party = svg_name and svg_name.lower() in third_party_svgs
                        
                        third_party_class_indicators = ['zlTvE', 'oauth', 'social']
                        has_third_party_class = any(indicator in button_class for indicator in third_party_class_indicators)
                        
                        if not is_third_party and not has_third_party_class:
                            submit_button = button
                            if enable_register_log:
                                print(f"[GlamaRegister][{self.thread_id}] ✅ 通过备用方法找到提交按钮（按钮{i+1}）")
                            break
                    except:
                        continue

            if submit_button and enable_register_log:
                disabled_status = "是" if submit_button.attr("disabled") is not None else "否"
                print(f"[GlamaRegister][{self.thread_id}] 最终选定的按钮: 是否禁用={disabled_status}, disabled属性值={submit_button.attr('disabled')}, class={submit_button.attr('class')[:50]}...")
            elif enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] ❌ 未找到合适的提交按钮")

            return submit_button
        except Exception as e:
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 查找提交按钮失败: {e}")
            return None


    def _enhanced_turnstile_handler(self, tab):
        """
        专注于双层 shadow DOM 的 Turnstile 处理方法
        """
        if enable_register_log:
            print(
                f"[GlamaRegister][{self.thread_id}] ==================== 开始处理 Turnstile 验证 ====================")

        # 等待 Turnstile 加载
        if enable_register_log:
            print(f"[GlamaRegister][{self.thread_id}] 等待 Turnstile 加载...")
        tab.wait(3, 5)

        for retry in range(self.retry_times):
            try:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}][{retry}] 尝试查找 Turnstile 容器")

                # 查找 Turnstile 容器元素
                turnstile_container = None
                selectors = [
                    "@id=cf-turnstile",  # 最常见的ID
                    "xpath=//*[contains(@id, 'cf-turnstile')]",
                    "xpath=//*[contains(@class, 'cf-turnstile')]",
                    "xpath=//*[contains(@id, 'cf-')]",
                    "xpath=//*[contains(@class, 'cf-')]",
                    "xpath=//div[contains(@style, 'width: 300px') and contains(@style, 'height: 65px')]"
                ]

                for selector in selectors:
                    try:
                        elements = tab.eles(selector, timeout=3)
                        if elements:
                            turnstile_container = elements[0]
                            if enable_register_log:
                                print(f"[GlamaRegister][{self.thread_id}][{retry}] 找到 Turnstile 容器: {selector}")
                            break
                    except:
                        continue

                if not turnstile_container:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}][{retry}] 未找到 Turnstile 容器")
                    continue

                # 获取shadow root
                shadow_root = None

                # 尝试直接从容器获取shadow root
                try:
                    shadow_root = turnstile_container.shadow_root
                except:
                    pass

                # 如果容器本身没有shadow root，尝试从子元素获取
                if not shadow_root:
                    child = turnstile_container.child()
                    if child:
                        try:
                            shadow_root = child.shadow_root
                        except:
                            pass

                if not shadow_root:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}][{retry}] 未找到shadow root")
                    continue

                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}][{retry}] 找到第一层shadow root")

                # 在shadow root中查找iframe
                iframe = shadow_root.ele("tag:iframe", timeout=5)

                if not iframe:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}][{retry}] 未找到iframe")
                    continue

                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}][{retry}] 找到iframe")

                # 获取iframe的位置信息
                try:
                    iframe_x, iframe_y = self._get_element_center(iframe)
                    if iframe_x is not None and iframe_y is not None:
                        # 模拟鼠标移动到iframe中心
                        tab.run_js(
                            f"document.elementFromPoint({iframe_x}, {iframe_y}).dispatchEvent(new MouseEvent('mouseover', {{clientX: {iframe_x}, clientY: {iframe_y}, bubbles: true}}));")

                        # 短暂停留
                        time.sleep(0.5)
                except:
                    # 如果获取位置失败，继续尝试
                    pass

                # 获取iframe内部的body
                iframe_body = iframe.ele("tag:body", timeout=5)
                if not iframe_body:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}][{retry}] 未找到iframe body")
                    continue

                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}][{retry}] 找到iframe body")

                # 获取body的shadow root（双层shadow DOM）
                body_shadow_root = None
                try:
                    body_shadow_root = iframe_body.shadow_root
                except:
                    pass

                # 在body的shadow root中查找复选框
                if body_shadow_root:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}][{retry}] 找到第二层shadow root")

                    checkbox = body_shadow_root.ele("xpath=//input[@type='checkbox']", timeout=3)
                    if checkbox:
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}][{retry}] 在双层 shadow DOM 中找到复选框")

                        # 直接点击复选框
                        try:
                            checkbox.click()
                            if enable_register_log:
                                print(f"[GlamaRegister][{self.thread_id}][{retry}] ✅ 成功点击复选框")
                        except Exception as e:
                            if enable_register_log:
                                print(f"[GlamaRegister][{self.thread_id}][{retry}] 点击复选框失败: {e}")

                        # 点击后等待验证完成
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}][{retry}] 点击复选框后等待验证完成")
                        time.sleep(3)

                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}] 🎉 双层shadow DOM方法成功!")
                        return
                    else:
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}][{retry}] 在第二层shadow root中未找到复选框")

                # 如果没有找到复选框或没有第二层shadow root，尝试直接使用sr方法
                checkbox = iframe_body.sr("xpath=//input[@type='checkbox']")
                if checkbox:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}][{retry}] 使用sr方法找到复选框")

                    # 直接点击复选框
                    try:
                        checkbox.click()
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}][{retry}] ✅ 成功点击复选框")
                    except Exception as e:
                        if enable_register_log:
                            print(f"[GlamaRegister][{self.thread_id}][{retry}] 点击复选框失败: {e}")

                    # 等待验证完成
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}][{retry}] 点击复选框后等待验证完成")
                    time.sleep(3)

                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 🎉 sr方法成功!")
                    return

                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}][{retry}] ❌ 第{retry + 1}次尝试失败")

            except Exception as e:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}][{retry}] Turnstile 处理出错: {e}")

            if retry < self.retry_times - 1:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}][{retry}] 等待 2-3 秒后重试...")
                tab.wait(2, 3)

        if enable_register_log:
            print(f"[GlamaRegister][{self.thread_id}] ==================== Turnstile 处理完成 ====================")

    def _click_submit_button(self, tab):
        """
        点击提交按钮（兼容旧代码）
        """
        submit_button = self._find_submit_button(tab)
        if self._click_button(submit_button):
            # 检查注册结果
            try:
                current_url = tab.url
                if current_url != self.GLAMA_SIGNUP_URL:
                    print(f"[GlamaRegister][{self.thread_id}] 页面已跳转到: {current_url}")
                    # 检查是否跳转到OTP验证页面
                    if "verify-otp" in current_url or "verify" in current_url:
                        print(f"[GlamaRegister][{self.thread_id}] 注册成功，已跳转到OTP验证页面")
                        return True
                    else:
                        print(f"[GlamaRegister][{self.thread_id}] 注册成功，页面跳转完成")
                        return True
            except:
                pass

            # 检查是否有错误信息
            error_indicators = [
                "xpath=//*[contains(text(), 'already exists')]",
                "xpath=//*[contains(text(), 'already registered')]",
                "xpath=//*[contains(text(), 'invalid email')]",
                "xpath=//*[contains(text(), 'try again')]",
                "xpath=//*[@class='error' or @class='alert']"
            ]

            for indicator in error_indicators:
                try:
                    error_ele = tab.ele(indicator, timeout=1)
                    if error_ele and error_ele.text.strip():
                        print(f"[GlamaRegister][{self.thread_id}] 注册失败，发现错误信息: '{error_ele.text}'")
                        return False
                except:
                    continue

            # 延迟检查
            time.sleep(2)
            try:
                final_url = tab.url
                if final_url != self.GLAMA_SIGNUP_URL:
                    print(f"[GlamaRegister][{self.thread_id}] 延迟检查：页面已跳转到: {final_url}")
                    return True
            except:
                pass

        return False

    def click_coordinates(self, tab, x, y):
        """
        直接点击指定坐标位置
        """
        js_code = f"""
            var element = document.elementFromPoint({x}, {y});
            if (element) {{
                element.dispatchEvent(new MouseEvent('click', {{
                    clientX: {x},
                    clientY: {y},
                    bubbles: true,
                    cancelable: true
                }}));
            }}
        """
        tab.run_js(js_code)
        if enable_register_log:
            print(f"[GlamaRegister][{self.thread_id}] 已点击坐标 ({x}, {y})")

    def human_like_click_coordinates(self, tab, x, y):
        """
        点击指定坐标
        """
        try:
            # 直接点击
            tab.run_js(f"""
                var element = document.elementFromPoint({x}, {y});
                if (element) {{
                    element.dispatchEvent(new MouseEvent('mousedown', {{
                        clientX: {x},
                        clientY: {y},
                        bubbles: true,
                        cancelable: true,
                        button: 0
                    }}));
                    
                    setTimeout(function() {{
                        element.dispatchEvent(new MouseEvent('mouseup', {{
                            clientX: {x},
                            clientY: {y},
                            bubbles: true,
                            cancelable: true,
                            button: 0
                        }}));
                        
                        element.dispatchEvent(new MouseEvent('click', {{
                            clientX: {x},
                            clientY: {y},
                            bubbles: true,
                            cancelable: true,
                            button: 0
                        }}));
                    }}, 50);
                }}
            """)

            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 已点击坐标 ({x}, {y})")
            return True

        except Exception as e:
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 坐标点击失败: {e}")
            return False

    def click_with_validation(self, tab, x, y):
        """
        点击前检查坐标位置是否有可点击元素
        """
        try:
            # 检查指定坐标的元素
            element_info = tab.run_js(f"""
                var element = document.elementFromPoint({x}, {y});
                if (element) {{
                    return {{
                        tagName: element.tagName,
                        className: element.className,
                        id: element.id,
                        clickable: element.onclick !== null ||
                                  element.tagName === 'BUTTON' ||
                                  element.tagName === 'A' ||
                                  element.style.cursor === 'pointer'
                    }};
                }}
                return null;
            """)

            if element_info:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 坐标 ({x}, {y}) 处的元素: {element_info}")

                # 执行点击
                tab.run_js(f"""
                    var element = document.elementFromPoint({x}, {y});
                    if (element) {{
                        element.click();
                    }}
                """)
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 已点击坐标 ({x}, {y})")
                return True
            else:
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 坐标 ({x}, {y}) 处没有元素")
                return False
        except Exception as e:
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 坐标点击验证失败: {e}")
            return False

    def _get_otp_from_email(self, email):
        """
        从邮件中获取OTP验证码
        
        Args:
            email (str): 邮箱地址
            
        Returns:
            str: OTP验证码，如果获取失败返回None
        """
        try:
            # 等待邮件到达
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 等待10秒以接收邮件...")
            time.sleep(10)
            
            # 获取邮件列表
            mail_api_url = "https://tempmail.plus/api/mails"
            params = {
                "email": "moyang303@mailto.plus",
                "limit": 20
            }
            
            response = requests.get(mail_api_url, params=params)
            if response.status_code != 200:
                print(f"[GlamaRegister][{self.thread_id}] 获取邮件列表失败: {response.status_code}")
                return None
                
            mail_data = response.json()
            if not mail_data.get("result") or mail_data.get("count", 0) == 0:
                print(f"[GlamaRegister][{self.thread_id}] 没有收到邮件")
                return None
                
            # 获取第一封邮件的ID
            mail_id = mail_data["mail_list"][0]["mail_id"]
            first_id = mail_data.get("first_id", mail_id)  # 获取first_id用于删除
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 找到邮件ID: {mail_id}, first_id: {first_id}")
            
            # 获取邮件详情
            mail_detail_url = f"https://tempmail.plus/api/mails/{mail_id}"
            params = {"email": "moyang303@mailto.plus"}
            
            response = requests.get(mail_detail_url, params=params)
            if response.status_code != 200:
                print(f"[GlamaRegister][{self.thread_id}] 获取邮件详情失败: {response.status_code}")
                return None
                
            mail_detail = response.json()
            if not mail_detail.get("result"):
                print(f"[GlamaRegister][{self.thread_id}] 邮件详情获取失败")
                return None
            
            # 从邮件文本中提取OTP
            text_content = mail_detail.get("text", "")
            html_content = mail_detail.get("html", "")
            
            # 尝试从文本内容中提取OTP
            otp_pattern = r'Your OTP is ([A-Z0-9]{6})'
            match = re.search(otp_pattern, text_content)
            if not match:
                # 如果文本中没有，尝试从HTML中提取
                match = re.search(otp_pattern, html_content)
            
            if match:
                otp = match.group(1)
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 成功提取OTP: {otp}")
                
                # 删除已读邮件
                if self._cleanup_mail(first_id):
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 已删除邮件")
                else:
                    if enable_register_log:
                        print(f"[GlamaRegister][{self.thread_id}] 删除邮件失败")
                
                return otp
            else:
                print(f"[GlamaRegister][{self.thread_id}] 无法从邮件中提取OTP")
                return None
                
        except Exception as e:
            print(f"[GlamaRegister][{self.thread_id}] 获取OTP时出错: {e}")
            return None
    
    def _handle_otp_verification(self, tab, email):
        """
        处理OTP验证
        
        Args:
            tab: 浏览器标签页
            email (str): 邮箱地址
            
        Returns:
            bool: 是否成功完成OTP验证
        """
        try:
            # 等待页面完全加载
            time.sleep(2)
            
            # 多次检查URL，因为页面可能需要时间跳转
            for i in range(3):
                current_url = tab.url
                if current_url != self.GLAMA_SIGNUP_URL:
                    break
                time.sleep(1)
            
            if current_url == self.GLAMA_SIGNUP_URL:
                print(f"[GlamaRegister][{self.thread_id}] 页面未跳转，可能注册失败")
                return False
            
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 已跳转到OTP验证页面: {current_url}")
            
            # 获取OTP验证码
            otp = self._get_otp_from_email(email)
            if not otp:
                print(f"[GlamaRegister][{self.thread_id}] 无法获取OTP验证码")
                return False
            
            # 查找OTP输入框
            otp_input = None
            selectors = [
                "xpath=//input[@name='code']",
                "xpath=//input[@placeholder='123456']",
                "xpath=//input[@type='text' and @name='code']",
                "xpath=//input[contains(@class, 'yYjut')]"
            ]
            
            for selector in selectors:
                try:
                    otp_input = tab.ele(selector, timeout=3)
                    if otp_input:
                        break
                except:
                    continue
            
            if not otp_input:
                print(f"[GlamaRegister][{self.thread_id}] 未找到OTP输入框")
                return False
            
            # 输入OTP
            otp_input.click()
            otp_input.clear()
            otp_input.input(otp)
            
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 已输入OTP: {otp}")
            
            # 查找并点击登录按钮
            login_button = None
            button_selectors = [
                "xpath=//button[@type='submit' and contains(text(), 'Login')]",
                "xpath=//button[contains(@class, 'ervFBh') and @type='submit']",
                "xpath=//button[@type='submit']"
            ]
            
            for selector in button_selectors:
                try:
                    login_button = tab.ele(selector, timeout=3)
                    if login_button:
                        break
                except:
                    continue
            
            if login_button:
                login_button.click()
                if enable_register_log:
                    print(f"[GlamaRegister][{self.thread_id}] 已点击登录按钮")
                
                # 等待登录完成
                time.sleep(3)
                
                # 检查是否登录成功
                final_url = tab.url
                if final_url != current_url:
                    print(f"[GlamaRegister][{self.thread_id}] ✅ 注册并登录成功！")
                    
                    # 等待页面完全加载到playground
                    time.sleep(3)
                    
                    # 检查是否跳转到playground
                    playground_url = tab.url
                    if "playground" in playground_url:
                        print(f"[GlamaRegister][{self.thread_id}] 已成功进入playground: {playground_url}")
                    
                    return True
                else:
                    print(f"[GlamaRegister][{self.thread_id}] 登录可能失败，页面未跳转")
                    return True  # 仍然返回True，因为注册本身已经成功
            else:
                print(f"[GlamaRegister][{self.thread_id}] 未找到登录按钮")
                return True  # 注册已成功，只是无法自动登录
                
        except Exception as e:
            print(f"[GlamaRegister][{self.thread_id}] 处理OTP验证时出错: {e}")
            return False

    def _save_cookies(self, tab, email):
        """
        保存登录后的cookies
        
        Args:
            tab: 浏览器标签页
            email (str): 邮箱地址
        """
        try:
            # 获取所有cookies
            cookies = tab.cookies()
            
            if enable_register_log:
                print(f"[GlamaRegister][{self.thread_id}] 获取到 {len(cookies)} 个cookies")
            
            # 创建保存目录
            cookies_dir = "cookies"
            if not os.path.exists(cookies_dir):
                os.makedirs(cookies_dir)
            
            # 使用邮箱用户名作为文件名
            username = email.split('@')[0]
            
            # 保存为JSON格式
            json_file = os.path.join(cookies_dir, f"{username}_cookies.json")
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(cookies, f, indent=2, ensure_ascii=False)
            
            # 同时保存为pickle格式（保留更多信息）
            pickle_file = os.path.join(cookies_dir, f"{username}_cookies.pkl")
            with open(pickle_file, 'wb') as f:
                pickle.dump(cookies, f)
            
            # 保存账户信息
            account_info = {
                "email": email,
                "cookies_file": json_file,
                "login_time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "playground_url": tab.url
            }
            
            account_file = os.path.join(cookies_dir, f"{username}_account.json")
            with open(account_file, 'w', encoding='utf-8') as f:
                json.dump(account_info, f, indent=2, ensure_ascii=False)
            
            print(f"[GlamaRegister][{self.thread_id}] ✅ Cookies已保存到: {json_file}")
            print(f"[GlamaRegister][{self.thread_id}] ✅ 账户信息已保存到: {account_file}")
            
            # 打印一些重要的cookie信息
            important_cookies = ['__cf_bm', 'cf_clearance', 'session', 'token']
            for cookie in cookies:
                if any(name in cookie.get('name', '').lower() for name in important_cookies):
                    print(f"[GlamaRegister][{self.thread_id}] 重要Cookie: {cookie['name']} = {cookie['value'][:20]}...")
            
        except Exception as e:
            print(f"[GlamaRegister][{self.thread_id}] 保存cookies时出错: {e}")

    def load_cookies(self, cookies_file):
        """
        加载保存的cookies
        
        Args:
            cookies_file (str): cookies文件路径
            
        Returns:
            list: cookies列表
        """
        try:
            if cookies_file.endswith('.json'):
                with open(cookies_file, 'r', encoding='utf-8') as f:
                    cookies = json.load(f)
            elif cookies_file.endswith('.pkl'):
                with open(cookies_file, 'rb') as f:
                    cookies = pickle.load(f)
            else:
                print(f"[GlamaRegister] 不支持的文件格式: {cookies_file}")
                return None
            
            print(f"[GlamaRegister] 成功加载 {len(cookies)} 个cookies")
            return cookies
            
        except Exception as e:
            print(f"[GlamaRegister] 加载cookies时出错: {e}")
            return None

    def _cleanup_mail(self, first_id):
        """
        删除已读邮件
        
        Args:
            first_id: 邮件的first_id
            
        Returns:
            bool: 是否成功删除
        """
        # 构造删除请求的URL和数据
        delete_url = "https://tempmail.plus/api/mails/"
        payload = {
            "email": self.temp_email_address,
            "first_id": first_id,
        }

        # 最多尝试5次
        for _ in range(5):
            try:
                response = self.session.delete(delete_url, data=payload)
                result = response.json().get("result")
                if result is True:
                    return True
            except:
                pass

            # 如果失败,等待0.5秒后重试
            time.sleep(0.5)

        return False

    def close(self):
        """关闭浏览器（仅当浏览器是由本类创建时）"""
        if self.browser_owned and self.browser:
            self.browser.quit()
        # 关闭session
        if hasattr(self, 'session'):
            self.session.close()


def test_glama_register_enhanced():
    """
    测试增强版 Glama.ai 注册功能
    """
    from faker import Faker

    fake = Faker()

    # 创建增强版注册器（会自动创建带反检测的浏览器）
    glama_register = GlamaRegisterEnhanced()

    try:
        # 生成随机名字和邮箱，使用指定的域名
        name = fake.name()
        username = fake.user_name()
        email = f"{username}@0d00-0721.top"

        print(f"开始注册 Glama.ai 账户（增强版）")
        print(f"名字: {name}")
        print(f"邮箱: {email}")
        print("-" * 50)

        # 执行注册
        tab, success = glama_register.sign_up(name, email)

        if success:
            print("✅ Glama.ai 注册成功!")
        else:
            print("❌ Glama.ai 注册失败!")

        # 保持浏览器打开以便查看结果
        input("按回车键关闭浏览器...")

    except Exception as e:
        print(f"测试过程中出错: {e}")
    finally:
        # 关闭浏览器
        glama_register.close()


def create_enhanced_browser_for_glama():
    """
    为 Glama 注册创建一个增强的浏览器实例
    可以在外部使用
    """
    options = ChromiumOptions()
    options.auto_port()
    options.new_env()

    # 添加 turnstilePatch 扩展
    turnstile_patch_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "turnstilePatch"))
    if os.path.exists(turnstile_patch_path):
        options.add_extension(turnstile_patch_path)
        print(f"[GlamaRegister] 已加载 turnstilePatch 扩展: {turnstile_patch_path}")
    else:
        print(f"[GlamaRegister] 警告: turnstilePatch 扩展未找到: {turnstile_patch_path}")

    # Linux环境优化配置
    current_platform = platform().lower()
    
    # Linux环境下的特殊配置
    if 'linux' in current_platform:
        # 禁用沙箱模式，Docker环境必需
        options.set_argument('--no-sandbox')
        options.set_argument('--disable-dev-shm-usage')
        options.set_argument('--disable-gpu')
        options.set_argument('--disable-extensions-except=' + turnstile_patch_path if os.path.exists(turnstile_patch_path) else '')
        options.set_argument('--load-extension=' + turnstile_patch_path if os.path.exists(turnstile_patch_path) else '')
        print(f"[GlamaRegister] Linux环境配置已启用")

    # 配置 User-Agent 伪装
    if enable_headless:
        if 'linux' in current_platform:
            platformIdentifier = "X11; Linux x86_64"
        elif platform() == "darwin":
            platformIdentifier = "Macintosh; Intel Mac OS X 10_15_7"
        elif platform() == "win32":
            platformIdentifier = "Windows NT 10.0; Win64; x64"
        else:
            platformIdentifier = "X11; Linux x86_64"  # 默认为Linux

        chrome_version = "130.0.0.0"
        user_agent = f"Mozilla/5.0 ({platformIdentifier}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome_version} Safari/537.36"
        options.set_user_agent(user_agent)
        options.headless()

    return Chromium(options)


# 使用示例:
if __name__ == "__main__":
    # 方法1：使用内置的增强浏览器
    test_glama_register_enhanced()

    # 方法2：手动使用
    # from faker import Faker
    # fake = Faker()
    #
    # # 创建增强版注册器
    # glama_register = GlamaRegisterEnhanced()
    #
    # name = fake.name()
    # username = fake.user_name()
    # email = f"{username}@0d00-0721.top"
    #
    # tab, success = glama_register.sign_up(name, email)
    # if success:
    #     print("Glama.ai 注册成功!")
    # else:
    #     print("Glama.ai 注册失败!")
    #
    # glama_register.close()

    # 方法3：使用外部创建的浏览器
    # browser = create_enhanced_browser_for_glama()
    # glama_register = GlamaRegisterEnhanced(browser)
    # # ... 执行注册
    # browser.quit()