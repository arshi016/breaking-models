"""my_bucket.py: OPTIONAL exercise for coders. The interview question: write a token bucket.

You only need to fill in take() below (3 steps, about 5 lines). Then run:

    python3 lab.py gw bucket --mine          (Windows: py lab.py gw bucket --mine)

The lab sends the same 200-request burst to your bucket and checks that 61 get in.
Stuck? The finished version is in chailab/gateway.py (class TokenBucket), or run:
    python3 lab.py gw bucket --show-code     (Windows: py lab.py gw bucket --show-code)
(If your take() never finishes, the lab stops waiting after 5 seconds and tells you.)
"""


class MyBucket(object):
    """A bucket holds up to `capacity`. It refills `refill` per second. A call takes n out of it."""

    def __init__(self, capacity, refill):
        self.capacity = capacity
        self.rate = refill
        self.level = float(capacity)      # the bucket starts full
        self.t = 0.0                      # the last time we looked

    def take(self, now, n):
        """now = seconds since start, n = how much this call needs.
        Return 0 if the call may go (and take n out of the bucket).
        Otherwise return how many WHOLE seconds to wait (like an HTTP Retry-After header)."""
        # TODO 1: refill. Add (now - self.t) * self.rate to self.level, but never go above self.capacity.
        #         Then remember the time:  self.t = now
        # TODO 2: if n fits (n <= self.level): take it out of self.level and return 0
        # TODO 3: otherwise return  int((n - self.level) / self.rate) + 1   (whole seconds, rounded up)
        raise NotImplementedError("fill in take() in fill_in/my_bucket.py")
