# Fast zap: the next channel is tuned in advance on another tuner (a pseudo recording, or a hidden Picture in Picture).
from random import randint

from enigma import ePoint, eSize, iRecordableService, pNavigation

from Components.config import config
from Components.NimManager import nimmanager
from Components.SystemInfo import BoxInfo
from Screens.InfoBar import InfoBar
from Screens.InfoBarGenerics import InfoBarPiP
from ServiceReference import isPlayableForCur

from .settings import cfg, debug

OPPOSITE = {"zapDown": "zapUp", "zapUp": "zapDown"}


def isIPTV(ref):
	return bool(ref and "://" in ref.getPath())


def sameTransponder(ref1, ref2):
	ids1, ids2 = ((x.getUnsignedData(4), x.getUnsignedData(2)) for x in (ref1, ref2))  # namespace, TSID
	return all(ids1) and ids1 == ids2


class FastZapMixin:
	def __init__(self):
		self.zapDirection = None  # set while enigma2 executes zapUp or zapDown
		self.recordings = {}  # reference of the channel tuned in advance: pseudo recording
		self.pipService = None  # the same for Picture in Picture
		self.zapSpeed = None
		self.benchmarkEnable = None  # replaces the setting fastZapEnable in the random mode of the benchmark
		self.benchmarkTimer = self.timer(self.zapDown)
		self.releaseTimer = self.timer(self.stopPrediction)
		self.recordEventTimer = self.timer(self.recordingsStopped)
		self.session.nav.record_event.append(self.recordEvent)

	# Zap with the keys of the plugin

	def zapUp(self):  # P-
		self.benchmarkTimer.stop()
		self.zapWithKey("zapUp")

	def zapDown(self):  # P+
		self.zapWithKey("zapDown")

	def zapWithKey(self, direction):
		self.speedLimitTimer.start(int(cfg.zapSpeedLimit_ms.value), True)
		self.infobar.LongButtonPressed = False  # not a zap of the Picture in Picture
		blockTimer = getattr(self.infobar, "pts_blockZap_timer", None)
		if blockTimer:
			blockTimer.stop()
		self.zapDirection = direction
		try:
			self.base[direction](self.infobar)
		finally:
			self.zapDirection = None

	# Called before and after every change of the channel

	def startZapMeasurement(self):
		self.infobar = InfoBar.instance
		if cfg.zapspeed_enable.value or cfg.fastZapBenchmarkMode.value != "false":
			if not self.zapSpeed:
				from .zapspeed import ZapSpeed
				self.zapSpeed = ZapSpeed(self)
			self.zapSpeed.start()

	def zapped(self, direction):
		if not self.infobar:
			return
		if self.zapSpeed:
			current = self.infobar.servicelist.getCurrentSelection()
			predicted = [*self.recordings, *([self.pipService] if self.pipService else [])]
			self.zapSpeed.setResult(current, "off" if not predicted else "fast" if current and current.toString() in predicted else "miss")
		direction = self.benchmark(direction)
		if self.canPredict():
			self.predict(direction)
		else:
			self.stopPrediction()

	def benchmark(self, direction):  # zaps on its own to compare the times
		mode = cfg.fastZapBenchmarkMode.value
		self.benchmarkEnable = None
		if mode == "false":
			self.benchmarkTimer.stop()
			return direction
		if mode.startswith("random"):
			test = randint(0, 2)
			self.benchmarkEnable = test != 2
			if test == 1:  # intentionally wrong
				direction = OPPOSITE[direction]
		self.benchmarkTimer.start(cfg.fastZapBenchmarkTime_ms.value, True)
		return direction

	# Prediction

	def canPredict(self):
		enabled = cfg.fastZapEnable.value if self.benchmarkEnable is None else self.benchmarkEnable
		if not enabled or BoxInfo.getItem("FCCactive"):  # Fast Channel Change of the box does the same
			return False
		if cfg.disablePreloadIPTV.value and isIPTV(self.session.nav.getCurrentlyPlayingServiceReference()):
			return False
		if self.freeTuners() < 2:
			debug("no free tuner for fast zap")
			return False
		return cfg.fastZapMethod.value == "record" or bool(self.pipService) or not InfoBarPiP.pipShown(self.infobar)

	def predict(self, direction):
		self.stopPrediction()
		directions = [direction]
		if cfg.fastZapBothDirections.value and cfg.fastZapMethod.value == "record" and self.freeTuners() > 2:
			directions.append(OPPOSITE[direction])
		current = self.infobar.servicelist.getCurrentSelection()
		for nextDirection in directions:
			ref = self.neighbour(nextDirection)
			if not ref or not ref.valid() or ref == current or ref.toString() in self.recordings:
				continue
			if not cfg.preloadIfSameTSID.value and sameTransponder(current, ref):
				debug("next channel is on the same transponder")
				continue
			if cfg.disablePreloadIPTV.value and isIPTV(ref):
				continue
			if cfg.fastZapMethod.value == "record":
				self.startRecording(ref)
			else:
				self.startPiP(ref)
		release = int(cfg.fastZapRelease_ms.value)
		if release and (self.recordings or self.pipService):
			self.releaseTimer.start(release, True)

	def neighbour(self, direction):
		# The next channel, found in the same way as in zapDown and zapUp of enigma2. The channel list is left unchanged.
		servicelist = self.infobar.servicelist
		current = servicelist.getCurrentSelection()
		if not current:
			return None
		path = servicelist.servicePath[:]
		startRoot = servicelist.startRoot
		down = direction == "zapDown"
		move = servicelist.moveDown if down else servicelist.moveUp
		ref = None
		if servicelist.inBouquet():
			while True:
				if config.usage.quickzap_bouquet_change.value and (servicelist.atEnd() if down else servicelist.atBegin()):
					if down:
						servicelist.nextBouquet()
						servicelist.moveTop()
					else:
						servicelist.prevBouquet()
						servicelist.moveEnd()
				else:
					move()
				ref = servicelist.getCurrentSelection()
				if not ref or ref == current or (self.session.pip.isPlayableForPipService(ref) if servicelist.dopipzap else isPlayableForCur(ref)):
					break
		else:
			move()
			ref = servicelist.getCurrentSelection()
		if servicelist.servicePath != path:
			servicelist.servicePath[:] = path
			servicelist.setRoot(path[-1])
			servicelist.startRoot = startRoot
		servicelist.setCurrentSelection(current)
		return ref

	def startRecording(self, ref):
		recording = self.session.nav.recordService(ref, False, pNavigation.isPseudoRecording | pNavigation.isFromSpecialJumpFastZap)
		if recording:
			if recording.prepareStreaming(False, True) or recording.start():  # descramble=False, includeecm=True
				debug("fast zap: no tuner for", ref.toString())
				self.session.nav.stopRecordService(recording)
				return
			self.recordings[ref.toString()] = recording
			debug("fast zap: tuned", ref.toString())

	def startPiP(self, ref):
		if not InfoBarPiP.pipShown(self.infobar):
			InfoBarPiP.showPiP(self.infobar)
		if not InfoBarPiP.pipShown(self.infobar):
			return
		self.pipService = ref.toString()
		pip = self.session.pip
		ref = pip.resolveAlternatePipService(ref)
		if ref:
			pip.playService(ref)
			if cfg.fastZapMethod.value == "pip_hidden":
				self.placePiP(0, 0, 0, 0)
				pip.setSizePosMainWindow(0, 0, 0, 0)
			else:
				self.placePiP(*config.av.pip.value)

	def placePiP(self, x, y, width, height):
		pip = self.session.pip
		pip.instance.move(ePoint(x, y))
		pip.instance.resize(eSize(width, height))
		pip["video"].instance.resize(eSize(width, height))

	def stopPrediction(self):
		self.releaseTimer.stop()
		if self.pipService:
			self.pipService = None
			if InfoBarPiP.pipShown(self.infobar):
				self.placePiP(*config.av.pip.value)
				InfoBarPiP.showPiP(self.infobar)  # switches it off
		recordings, self.recordings = self.recordings, {}
		for recording in recordings.values():
			self.session.nav.stopRecordService(recording)

	def recordEvent(self, service, event):
		if event == iRecordableService.evRecordStopped and self.recordings:
			self.recordEventTimer.start(500, True)

	def recordingsStopped(self):
		# RecordTimer has stopped the pseudo recordings to get a tuner: drop the references, they would block it.
		if not self.session.nav.getRecordings(False, pNavigation.isFromSpecialJumpFastZap):
			self.recordings = {}

	# Tuners

	def activeRecordings(self):  # (service, type, tuner) without the ones of this plugin
		return [x for x in self.session.nav.getRecordingsServicesAndTypesAndSlotIDs() if not x[1] & pNavigation.isFromSpecialJumpFastZap]

	def usedTuners(self):
		return len({x[2] for x in self.activeRecordings() if x[2] >= 0})

	def freeTuners(self):  # with the one of live TV
		return sum(1 for x in nimmanager.nim_slots if x.isEnabled()) - self.usedTuners()
