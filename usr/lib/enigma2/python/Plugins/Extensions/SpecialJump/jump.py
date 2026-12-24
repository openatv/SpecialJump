# Jumps in time shift and recordings, marks and the P+/P- keys.
from os.path import getsize

from Components.config import config
from Screens.InfoBar import InfoBar
from Screens.InfoBarGenerics import InfoBarCueSheetSupport, InfoBarSeek, InfoBarShowHide, InfoBarTimeshift, NumberZap

from . import _
from .settings import cfg, debug

PTS = 90000  # per second
NUMBER_KEYS = {  # key: direction and setting of enigma2 for the jump
	1: (-1, "selfdefined_13"), 3: (1, "selfdefined_13"),
	4: (-1, "selfdefined_46"), 6: (1, "selfdefined_46"),
	7: (-1, "selfdefined_79"), 9: (1, "selfdefined_79")
}


class JumpMixin:
	def __init__(self):
		self.jumpIndex = 0  # position in the list of distances, 0 until the direction changes
		self.lastDirection = 0  # 1 = forward, -1 = backward
		self.lastSize = None
		self.jumpTime = 0  # sum of the jumps since the last timeout, or a text
		self.jumpTimer = self.timer(self.jumpTimeout)
		self.settleTimer = self.timer(self.jumpAfterSettle)
		self.settleSeconds = 0
		# P+/P-
		self.messageTimer = self.timer(self.messageTimeout)
		self.zapUpTimer = self.timer(self.doNothing)  # P- was pressed, zap when it is pressed again
		self.zapDownTimer = self.timer(self.doNothing)  # the same for P+
		self.timeshiftStoppedTimer = self.timer(self.doNothing)  # allows zapping
		self.reachedLiveTimer = self.timer(self.doNothing)  # blocks zapping after a jump from time shift to live TV
		self.speedLimitTimer = self.timer(self.doNothing)
		self.lastChannelUpWasJump = False

	# Position and state

	def getSeek(self):
		service = self.session.nav.getCurrentService()
		return service and service.seek()

	def isSeekable(self):  # in live TV: time shift is active and the position is in the past
		seek = self.getSeek()
		return bool(seek and seek.isCurrentlySeekable())

	def isPaused(self):
		return self.infobar.seekstate == self.infobar.SEEK_STATE_PAUSE

	def isWinding(self):  # fast or slow motion
		return bool(self.infobar.seekstate[1] or self.infobar.seekstate[2])

	def pause(self):
		InfoBarSeek.pauseService(self.infobar)

	def unPause(self):
		InfoBarSeek.unPauseService(self.infobar)

	def timeshiftSize(self):  # in kB, that is about 1 ms per kB
		service = self.session.nav.getCurrentService()
		timeshift = service and service.timeshift()
		try:
			return getsize(timeshift.getTimeshiftFilename()) // 1024 if timeshift else -1
		except OSError:  # no file yet, or time shift in the memory
			return -1

	# Jumps

	def distance(self, size, index):
		return getattr(cfg, f"specialJump{'2_' if size == 'full2' else ''}{min(index, 7)}").value

	def specialJump(self, direction, size):
		first = int(cfg.smallSpecialJumpStart.value) if size == "small" else 0
		if size != self.lastSize:
			self.lastSize = size
			self.lastDirection = 0
		if self.lastDirection == 0:
			self.jumpIndex = first
		elif self.lastDirection != direction or self.jumpIndex > first:
			self.jumpIndex += 1
		self.lastDirection = direction
		self.jump(direction * self.distance(size, self.jumpIndex), cfg.specialJumpMuteTime_ms.value)

	def programmableJump(self, number):
		self.fixedJump(int(getattr(cfg, f"jump{number}").value), getattr(cfg, f"jump{number}action").value)

	def numberKey(self, number):
		if self.mode == "TV" and not self.isSeekable():
			self.session.openWithCallback(self.numberEntered, NumberZap, number, self.infobar.searchNumber)
			return
		direction, setting = NUMBER_KEYS.get(number, (0, None))
		self.fixedJump(direction * int(getattr(config.seek, setting).value) if direction else 0)  # 0: only shows the position

	def numberEntered(self, service=None, bouquet=None, *args):
		if service:
			self.infobar.selectAndStartService(service, bouquet)

	def fixedJump(self, seconds, action="nothing"):
		mute = cfg.jumpMuteTime_ms.value
		if action.startswith("sub"):
			self.setSubtitleTrack(int(action[-1]) - 1)
			self.showSubtitleTracks()
		elif action.startswith("audio"):
			self.setAudioTrack(int(action[-1]) - 1)
			self.showAudioTracks()
			mute = 0
		self.jump(seconds, mute)

	def jump(self, seconds, mute):
		seek = self.getSeek()
		if not seek:
			return
		self.jumpTime += seconds
		self.showJump(mute)
		if self.settleTimer.isActive():  # time shift has just been activated, jump when it is ready
			self.settleSeconds += seconds
		elif seek.isCurrentlySeekable():
			self.seekRelative(seconds)
		else:
			InfoBarTimeshift.activateTimeshiftEndAndPause(self.infobar)
			settle = int(cfg.timeshiftSettle_ms.value)
			if settle:
				self.settleSeconds = seconds
				self.settleTimer.start(settle, True)
			else:
				self.unPause()
				self.seekRelative(seconds)

	def jumpAfterSettle(self):
		if self.isSeekable():
			self.unPause()
			self.seekRelative(self.settleSeconds)

	def seekRelative(self, seconds):
		debug("jump", seconds)
		paused = self.isPaused()  # when paused, only the last one of several jumps would have an effect
		if paused:
			self.unPause()
		InfoBarSeek.doSeekRelative(self.infobar, seconds * PTS)
		if paused:
			self.pause()

	def showJump(self, mute, cuts=False):
		self.jumpTimer.start(int(cfg.specialJumpTimeout_ms.value), True)
		if cuts:
			self.window("SpecialJumpInfoBarCuts").showJump(self.jumpTime)
		elif cfg.show_infobar.value:
			self.window("SpecialJumpInfoBar").showJump(self.jumpTime)
		self.mute(int(mute))

	def jumpTimeout(self):
		self.jumpIndex = 0
		self.lastDirection = 0
		self.jumpTime = 0
		self.hideWindow("SpecialJumpInfoBar")
		self.closeWindow("SpecialJumpInfoBarCuts")  # its time line would read the position twice a second, even when hidden

	# Marks

	def jumpMark(self, direction):
		if self.doubleAction:
			return
		showInfobar = config.usage.show_infobar_on_skip.value
		if cfg.show_infobar_on_jumpPreviousNextMark.value == "yes":
			config.usage.show_infobar_on_skip.value = True
		try:
			if direction < 0:
				InfoBarCueSheetSupport.jumpPreviousMark(self.infobar)
			else:
				InfoBarCueSheetSupport.jumpNextMark(self.infobar)
		finally:
			config.usage.show_infobar_on_skip.value = showInfobar
		self.mute(int(cfg.jumpMuteTime_ms.value))
		self.jumpTime = 0

	def toggleMark(self, markType):
		if markType == InfoBarCueSheetSupport.CUT_TYPE_MARK:
			if not self.doubleAction:
				InfoBarCueSheetSupport.toggleMark(self.infobar)
			return
		self.doubleAction = True
		position = InfoBarCueSheetSupport.cueGetCurrentPosition(self.infobar)
		service = self.session.nav.getCurrentService()
		cue = service and service.cueSheet()
		if position is None or not cue:
			return
		marks = [x for x in cue.getCutList() if x[1] == markType]
		nearest = min(marks, key=lambda x: abs(x[0] - position), default=None)
		if nearest and abs(nearest[0] - position) < 10 * PTS:
			InfoBarCueSheetSupport.removeMark(self.infobar, nearest)
		else:
			InfoBarCueSheetSupport.addMark(self.infobar, (position, markType))
		cue.setCutListEnable(0)  # to move freely in the movie
		self.jumpTime = _("toggle in") if markType == InfoBarCueSheetSupport.CUT_TYPE_IN else _("toggle out")
		self.showJump(0, cuts=True)
		self.jumpTime = 0

	# OK

	def handleOK(self):
		if self.isWinding():
			self.pause()
			self.unPause()
		elif self.isPaused():
			self.unPause()
		else:
			InfoBarShowHide.OkPressed(self.infobar)

	def handleOKlong(self):
		if self.isSeekable():
			InfoBarTimeshift.stopTimeshift(self.infobar)
			self.timeshiftStoppedTimer.start(int(cfg.zapAfterTSstopTime_ms.value), True)
		else:
			InfoBar.showMovies(self.infobar)

	# P+ and P-

	def showInfoBar(self):
		InfoBarSeek.showAfterSeek(self.infobar)

	def showMessage(self, text):
		duration = int(cfg.zapFromTimeshiftMessageTime_ms.value)
		if duration:
			self.window("ZapMessage").showMessage(text)
			self.messageTimer.start(duration, True)

	def showZapWarning(self):
		self.showMessage(_("Timeshift: 'long OK' & zap") if cfg.EnableSpecialJump2.value else _("Timeshift: 2x P+/P- = zap"))

	def messageTimeout(self):
		self.hideWindow("ZapMessage")

	def jumpsWithChannelKeys(self, paused):  # SpecialJump 2: P+/P- jump while the infobar is shown
		return cfg.EnableSpecialJump2.value and self.infobar.shown and (self.isPaused() == paused or (self.jumpTimer.isActive() and self.lastSize == "full2"))

	def protectTimeshift(self, limit):
		limit = int(limit)
		return limit != -1 and self.timeshiftSize() > limit and (not self.lcdOn or not cfg.zap_ProtectOnlyWhenBlanked.value)

	def startZapKeyTimer(self, timer):
		timer.start(int(cfg.zapFromTimeshiftTime_ms.value), True)

	def pauseWithChannelKey(self):
		self.pause()
		if cfg.EnableSpecialJump2.value:
			self.hideWindow("SpecialJumpInfoBar")

	def channelDown(self):
		if self.mode == "MP":
			self.channelDownMovie()
		elif self.isSeekable():
			self.channelDownTimeshift()
		elif self.timeshiftStoppedTimer.isActive() or self.zapUpTimer.isActive():  # just stopped time shift, or pressed twice
			self.zapUp()
		elif self.protectTimeshift(cfg.zapM_ProtectTimeshiftBuffer_ms.value):
			self.startZapKeyTimer(self.zapUpTimer)
			self.showZapWarning()
			InfoBarTimeshift.activateTimeshiftEndAndPause(self.infobar)  # not just pause
		elif not self.speedLimitTimer.isActive():
			self.zapUp()
			self.zapUpTimer.stop()

	def channelDownMovie(self):
		if self.jumpsWithChannelKeys(True):
			if self.isPaused():
				self.unPause()
			self.specialJump(-1, "full2")
		elif not self.isPaused():
			self.pauseWithChannelKey()
		elif cfg.EnableSpecialJump2.value:
			self.showInfoBar()
		else:
			self.infobar.hide()
			self.hideWindow("SpecialJumpInfoBar")

	def channelDownTimeshift(self):
		if self.jumpsWithChannelKeys(True):
			if self.isPaused() and not self.jumpTimer.isActive():
				self.unPause()
			self.specialJump(-1, "full2")
		elif self.zapUpTimer.isActive():  # pressed twice
			self.zapUp()
		elif self.isPaused():
			self.startZapKeyTimer(self.zapUpTimer)
			self.showZapWarning()
			self.hideWindow("SpecialJumpInfoBar")
			self.showInfoBar()
		else:
			self.pauseWithChannelKey()

	def channelUp(self):
		if self.mode == "MP":
			self.channelUpMovie()
		elif self.isSeekable():
			self.channelUpTimeshift()
		else:
			self.channelUpLive()

	def channelUpMovie(self):
		if self.isWinding():
			self.pause()
			self.unPause()
		elif self.jumpsWithChannelKeys(False):
			if self.isPaused():
				self.unPause()
			self.specialJump(1, "full2")
		else:
			self.unPause()
			self.showInfoBar()

	def channelUpTimeshift(self):
		if self.isWinding():
			self.pause()
			self.unPause()
			self.showInfoBar()
		elif self.jumpsWithChannelKeys(False):
			self.specialJump(1, "full2")
			self.lastChannelUpWasJump = True
			self.reachedLiveTimer.start(int(cfg.blockZapAfterTSliveTime_ms.value), True)
		elif self.zapDownTimer.isActive():  # pressed twice
			self.zapDown()
			self.lastChannelUpWasJump = False
		elif self.isPaused():
			self.showInfoBar()
			self.unPause()
		else:
			if not cfg.EnableSpecialJump2.value:
				self.startZapKeyTimer(self.zapDownTimer)
				self.showZapWarning()
			self.showInfoBar()

	def channelUpLive(self):
		twice = self.timeshiftStoppedTimer.isActive() or self.zapDownTimer.isActive()
		if not twice and self.protectTimeshift(cfg.zapP_ProtectTimeshiftBuffer_ms.value):
			self.startZapKeyTimer(self.zapDownTimer)
			self.showZapWarning()
		elif self.reachedLiveTimer.isActive() and self.lastChannelUpWasJump:
			self.showMessage(_("Timeshift: wait, then zap"))
		elif twice:
			self.zapDown()
			self.reachedLiveTimer.stop()
		elif not self.speedLimitTimer.isActive():
			self.zapDown()
			self.zapDownTimer.stop()
			self.lastChannelUpWasJump = False
