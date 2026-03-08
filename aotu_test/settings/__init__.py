"""
============================
Project: HttpTest
Author:益世界- 弗拉格
Time:2023/6/19 14:02
E-mail:fulage@ewan.cn
Company:益世界
Site: https://www.yiworld.com/
============================
"""

import os

if os.environ.get("ENV") == "pro":
    from .pro import *
elif os.environ.get("ENV") == "test":
    from .test import *
else:
    from .pro import *
