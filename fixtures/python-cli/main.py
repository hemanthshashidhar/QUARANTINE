import os
import time

print("Hello from the disposable environment", flush=True)
print("uid", os.getuid(), "interfaces", sorted(os.listdir("/sys/class/net")), flush=True)
time.sleep(45)
