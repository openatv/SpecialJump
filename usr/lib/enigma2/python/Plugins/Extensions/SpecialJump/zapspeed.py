# Measures the time until the picture of a new channel is shown.
from os.path import exists

from . import _
from .settings import cfg, debug

INTERVAL = 50  # ms
VIDEO_HEIGHT = "/proc/stb/vmpeg/0/yres"  # 0 while there is no picture
RESULTS = ("off", "miss", "fast")
CATEGORIES = {1: "SD", 22: "SD", 25: "HD", 31: "UHD"}  # service type
COLUMNS = ("UHD", "HD", "SD", "??", "tot")
TEXTS = {"off": _("off"), "miss": _("miss"), "fast": _("fast"), "tot": _("total")}


def videoHeight():
	try:
		with open(VIDEO_HEIGHT) as fd:
			return int(fd.read(), 16)
	except (OSError, ValueError):
		return 0


class ZapSpeed:
	def __init__(self, parent):
		self.parent = parent
		self.elapsed = 0
		self.pictureGone = False
		self.result = "off"
		self.category = "??"
		self.zaps = {(x, y): 0 for x in RESULTS for y in COLUMNS}
		self.times = dict.fromkeys(self.zaps, 0)  # sum in ms
		self.errors = dict.fromkeys(self.zaps, 0)
		self.pollTimer = parent.timer(self.poll)
		self.boxTimer = parent.timer(lambda: parent.hideWindow("AudioSubsInfobox", "Zapspeed"))

	def start(self):
		self.elapsed = 0
		self.pictureGone = False
		if exists(VIDEO_HEIGHT):
			self.pollTimer.start(INTERVAL, False)

	def setResult(self, ref, result):
		self.result = result
		self.category = CATEGORIES.get(ref.getData(0), "??") if ref else "??"

	def poll(self):
		self.elapsed += INTERVAL
		if videoHeight() == 0:
			self.pictureGone = True
		elif self.pictureGone:
			self.pollTimer.stop()
			for column in (self.category, "tot"):
				self.zaps[(self.result, column)] += 1
				self.times[(self.result, column)] += self.elapsed
			self.show()
			return
		if self.elapsed >= cfg.zapspeedMeasureTimeout_ms.value:
			self.pollTimer.stop()
			if self.pictureGone:
				debug("zap error: no picture")
				for column in (self.category, "tot"):
					self.errors[(self.result, column)] += 1
				if cfg.fastZapBenchmarkMode.value.endswith("_stop"):
					self.parent.benchmarkTimer.stop()

	def show(self):
		debug(f"{self.result} zap {self.elapsed} ms")
		if cfg.zapspeedVerbosity.value == "off":
			return
		streams = [("", _("%s zap t=") % TEXTS[self.result], f"{self.elapsed}ms", "")]
		for result in RESULTS:
			streams.append(("", "", "", ""))
			for column in COLUMNS:
				zaps = self.zaps[(result, column)]
				average = f"{self.times[(result, column)] // zaps}ms" if zaps else "-"
				streams.append((self.errors[(result, column)] or "", f"t {TEXTS[result]} {TEXTS.get(column, column)}", average, zaps))
		self.parent.window("AudioSubsInfobox", "Zapspeed").showStreams(streams, 0, cfg.zapspeedVerbosity.value, "zapspeed", cfg.zapspeed_anchor.value)
		self.boxTimer.start(int(cfg.zapspeedTimeout_ms.value), True)
