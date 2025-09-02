function getRandomInt(min, max) {
    return Math.floor(Math.random() * (max - min + 1)) + min;
}

function getRandomFloat(min, max) {
    return Math.random() * (max - min) + min;
}

// 增强的反检测脚本
console.log("[TurnstilePatch] Enhanced anti-detection script loaded");

// 1. 动态生成鼠标坐标，避免固定值
let screenX = getRandomInt(800, 1200);
let screenY = getRandomInt(400, 600);

// 2. 模拟真实的鼠标移动轨迹
let lastMouseX = screenX;
let lastMouseY = screenY;
let mouseVelocity = { x: 0, y: 0 };

// 3. 重写 MouseEvent 的多个属性
Object.defineProperty(MouseEvent.prototype, 'screenX', {
    get: function() {
        // 添加微小的随机偏移，模拟真实鼠标抖动
        return this._screenX || (screenX + getRandomFloat(-2, 2));
    },
    set: function(value) {
        this._screenX = value;
    }
});

Object.defineProperty(MouseEvent.prototype, 'screenY', {
    get: function() {
        return this._screenY || (screenY + getRandomFloat(-2, 2));
    },
    set: function(value) {
        this._screenY = value;
    }
});

// 4. 增强 clientX 和 clientY
Object.defineProperty(MouseEvent.prototype, 'clientX', {
    get: function() {
        return this._clientX || (this.screenX - getRandomInt(100, 300));
    },
    set: function(value) {
        this._clientX = value;
    }
});

Object.defineProperty(MouseEvent.prototype, 'clientY', {
    get: function() {
        return this._clientY || (this.screenY - getRandomInt(100, 200));
    },
    set: function(value) {
        this._clientY = value;
    }
});

// 5. 模拟真实的时间戳
const originalTimeStamp = Object.getOwnPropertyDescriptor(Event.prototype, 'timeStamp');
Object.defineProperty(Event.prototype, 'timeStamp', {
    get: function() {
        if (this._fakeTimeStamp) return this._fakeTimeStamp;
        return originalTimeStamp.get.call(this);
    },
    set: function(value) {
        this._fakeTimeStamp = value;
    }
});

// 6. 增强 PointerEvent
if (window.PointerEvent) {
    Object.defineProperty(PointerEvent.prototype, 'screenX', {
        get: function() {
            return this._screenX || (screenX + getRandomFloat(-1, 1));
        },
        set: function(value) {
            this._screenX = value;
        }
    });

    Object.defineProperty(PointerEvent.prototype, 'screenY', {
        get: function() {
            return this._screenY || (screenY + getRandomFloat(-1, 1));
        },
        set: function(value) {
            this._screenY = value;
        }
    });
}

// 7. 模拟真实的用户代理特征
Object.defineProperty(navigator, 'webdriver', {
    get: () => undefined
});

// 8. 隐藏自动化标识
Object.defineProperty(window, 'chrome', {
    get: () => ({
        runtime: {},
        // 模拟真实 Chrome 对象
    })
});

// 9. 增强 WebGL 指纹
const getParameter = WebGLRenderingContext.prototype.getParameter;
WebGLRenderingContext.prototype.getParameter = function(parameter) {
    if (parameter === 37445) {
        return 'Intel Inc.'; // 模拟真实显卡厂商
    }
    if (parameter === 37446) {
        return 'Intel(R) HD Graphics 620'; // 模拟真实显卡型号
    }
    return getParameter.call(this, parameter);
};

// 10. 增强 Canvas 指纹
const toDataURL = HTMLCanvasElement.prototype.toDataURL;
HTMLCanvasElement.prototype.toDataURL = function() {
    if (this.width === 220 && this.height === 30) {
        // 检测到指纹检测画布，返回随机化的数据
        const canvas = document.createElement('canvas');
        canvas.width = 220;
        canvas.height = 30;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = `rgb(${getRandomInt(0,255)},${getRandomInt(0,255)},${getRandomInt(0,255)})`;
        ctx.fillRect(0, 0, 220, 30);
        return canvas.toDataURL();
    }
    return toDataURL.apply(this, arguments);
};

// 11. 模拟真实的硬件并发
Object.defineProperty(navigator, 'hardwareConcurrency', {
    get: () => 4 + getRandomInt(-2, 4) // 随机化 CPU 核心数
});

// 12. 增强媒体设备检测
if (navigator.mediaDevices && navigator.mediaDevices.enumerateDevices) {
    const originalEnumerateDevices = navigator.mediaDevices.enumerateDevices;
    navigator.mediaDevices.enumerateDevices = async function() {
        const devices = await originalEnumerateDevices.call(this);
        // 随机化设备信息
        return devices.map((device, index) => ({
            ...device,
            deviceId: 'fake_device_' + index + '_' + Math.random().toString(36).substr(2, 9)
        }));
    };
}

// 13. 防止 Turnstile 检测页面可见性
Object.defineProperty(document, 'hidden', {
    get: () => false
});

Object.defineProperty(document, 'visibilityState', {
    get: () => 'visible'
});

// 14. 模拟真实的电池状态
if (navigator.getBattery) {
    const originalGetBattery = navigator.getBattery;
    navigator.getBattery = async function() {
        return {
            charging: Math.random() > 0.5,
            chargingTime: Infinity,
            dischargingTime: getRandomInt(10000, 50000),
            level: getRandomFloat(0.2, 0.9)
        };
    };
}

console.log("[TurnstilePatch] Enhanced anti-detection measures activated");