"""支持 python -m dqcheck 直跑。"""

import sys

from .cli import main

sys.exit(main())
