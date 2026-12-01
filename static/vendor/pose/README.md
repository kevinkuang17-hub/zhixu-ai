MoveNet SinglePose Lightning v4（Google，Apache-2.0），ONNX 转换版取自 github.com/Kazuhito00/MoveNet-Python-Example（Apache-2.0）。
输入 [1,192,192,3] int32（RGB 0~255），输出 [1,1,17,3] = 17 个关键点的 (y, x, 置信度)，坐标 0~1。
2026-09-29 用于家庭答题运动打卡计数（髋部 11/12、手腕 9/10），在孩子电脑浏览器里由 onnxruntime-web（static/vendor/ort，MIT）本地运行，视频不上传。
