import warnings

from slowapi import Limiter
from slowapi.util import get_remote_address

# 共享实例,避免 routers 之间循环 import
# 默认 in-memory(单机)。生产多副本时设 RATELIMIT_STORAGE_URI=redis://...
#
# config_filename 指向一个不存在的文件,目的是绕过 slowapi 内部 starlette Config
# 默认自动读 ./.env 的行为——Windows 平台默认 GBK 编码读 UTF-8 中文注释会崩。
# 我们的 .env 已经由 main.py 里 load_dotenv() 读过,slowapi 不需要再读一次。
with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Config file .* not found")
    limiter = Limiter(key_func=get_remote_address, config_filename="__skip_dotenv__")
