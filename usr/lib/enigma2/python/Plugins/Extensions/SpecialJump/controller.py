# The part of the plugin that runs during the whole session. Its windows and tools are loaded when they are used.
from importlib import import_module
from os import readlink, remove
from os.path import basename, dirname, exists, islink, join

from enigma import eDBoxLCD, eTimer, getDesktop, iPlayableService

from Components.ActionMap import loadKeymap, removeKeymap
from Components.config import config
from Components.ServiceEventTracker import ServiceEventTracker
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
import Screens.Standby

from . import _
from .fastzap import FastZapMixin
from .jump import JumpMixin
from .settings import cfg, debug, scalePositions
from .tracks import TracksMixin

PLUGINPATH = dirname(__file__)


class EventTracker(Screen):
	skin = """<screen name="SpecialJump_SpecialJumpEventTracker" position="0,0" size="0,0" />"""

	def __init__(self, session, callback):
		Screen.__init__(self, session)
		self.skinName = ["SpecialJump_SpecialJumpEventTracker"]
		events = (iPlayableService.evStart, iPlayableService.evEnd, iPlayableService.evUpdatedInfo, iPlayableService.evUpdatedEventInfo)
		self.tracker = ServiceEventTracker(screen=self, eventmap=dict.fromkeys(events, callback))
		self.onLayoutFinish.append(self.skinLoaded)

	def skinLoaded(self):  # also after a change of the skin without a restart, the size of the desktop can be different then
		desktop = getDesktop(0).size()
		scalePositions(desktop.width(), desktop.height())


class SpecialJump(JumpMixin, TracksMixin, FastZapMixin):
	def __init__(self, session, base):
		self.session = session
		self.base = base  # the functions of enigma2 for zapUp and zapDown
		self.infobar = None  # InfoBar or movie player of the last action
		self.mode = None  # "TV" or "MP" (movie player)
		self.windows = {}
		self.doubleAction = False  # a "long" action was executed, ignore the "break" action of the same key
		self.skipTeletext = False
		self.lcdOn = True
		self.activeKeymap = None
		JumpMixin.__init__(self)
		TracksMixin.__init__(self)
		FastZapMixin.__init__(self)
		self.serviceTimer = self.timer(self.serviceChanged)
		self.tracker = session.instantiateDialog(EventTracker, self.serviceEvent)
		config.misc.standbyCounter.addNotifier(self.enterStandby, initial_call=False)
		self.takeOverKeymapLink()
		self.loadSelectedKeymap()

	def timer(self, callback):
		timer = eTimer()
		timer.callback.append(callback)
		return timer

	def window(self, name, *args):
		# The windows are created when they are shown for the first time.
		key = (name, *args)
		if key not in self.windows:
			from . import screens
			self.windows[key] = self.session.instantiateDialog(getattr(screens, name), *args)
		return self.windows[key]

	def hideWindow(self, name, *args):
		window = self.windows.get((name, *args))
		if window and window.shown:
			window.hide()

	def closeWindow(self, name, *args):
		window = self.windows.pop((name, *args), None)
		if window:
			self.session.deleteDialog(window)

	# Service, standby

	def serviceEvent(self):
		if not self.muteTimer.isActive():
			self.serviceTimer.start(100, True)

	def serviceChanged(self):
		self.setFixedVolume()
		if not self.lcdOn and cfg.LCDonOnEventChange.value:
			self.restoreLCDBrightness()

	def enterStandby(self, element):
		debug("standby")
		self.benchmarkTimer.stop()
		self.stopPrediction()
		Screens.Standby.inStandby.onClose.append(self.powerOn)

	def powerOn(self):
		debug("power on")
		self.lcdOn = True
		if cfg.EMCdirsHideOnPowerup.value:
			self.hideEMCdirs(True)

	# Keymap

	def takeOverKeymapLink(self):
		# Older versions selected the keymap with a link keymap.xml, which enigma2 loads together with the plugin.
		link = join(PLUGINPATH, "keymap.xml")
		if islink(link):
			removeKeymap(link)
			linked = basename(readlink(link))
			if linked in cfg.keymapFile.choices:
				cfg.keymapFile.value = linked
				cfg.keymapFile.save()
			try:
				remove(link)
			except OSError as err:
				print(f"[SpecialJump] Error: {err}")

	def loadSelectedKeymap(self):
		selected = cfg.keymapFile.value
		if selected == self.activeKeymap:
			return
		if self.activeKeymap:
			removeKeymap(join(PLUGINPATH, self.activeKeymap))
			self.activeKeymap = None
		try:
			keymap = join(PLUGINPATH, selected)
			if not exists(keymap):
				raise OSError(f"{selected} not found")
			loadKeymap(keymap)
			self.activeKeymap = selected
		except Exception as err:  # a keymap of the user can contain anything
			print(f"[SpecialJump] Error: keymap {selected} failed to load: {err}")
			self.session.open(MessageBox, _("Could not change keymap. Check that files exist and see log file for details."), type=MessageBox.TYPE_ERROR, timeout=30)

	def doNothing(self):
		pass

	def clearDoubleAction(self):
		self.doubleAction = False

	# LCD

	def toggleLCDBlanking(self):
		if self.lcdOn:
			self.setLCDBrightness(0)
			self.lcdOn = False
		else:
			self.restoreLCDBrightness()

	def setLCDBrightness(self, value):
		eDBoxLCD.getInstance().setLCDBrightness(min(255, value * 255 // 10))

	def restoreLCDBrightness(self):
		self.setLCDBrightness(config.lcd.standby.value if Screens.Standby.inStandby else config.lcd.bright.value)
		self.lcdOn = True

	# Hidden directories of EMC

	def hideEMCdirs(self, hide):
		try:
			config.EMC.cfghide_enable.value = hide
		except (AttributeError, KeyError):
			debug("EMC is not installed")
		try:
			from .addons_private import SpecialJumpPrivateAddons  # optional, not part of the plugin
		except ImportError:
			return
		addons = SpecialJumpPrivateAddons()
		if hide:
			addons.SJprivateHide()
		else:
			addons.SJprivateShow()

	def askEMCpin(self):
		def checked(correct):
			if correct:
				self.hideEMCdirs(False)
		from Screens.InputBox import PinInput
		self.session.openWithCallback(checked, PinInput, pinList=[cfg.EMCdirsShowPin.value], triesEntry=config.ParentalControl.retries.servicepin, title=cfg.EMCdirsShowText.value, windowTitle=cfg.EMCdirsShowWindowTitle.value)

	# Other plugins

	def callPlugin(self, name):
		self.doubleAction = True
		try:
			main = import_module(f"Plugins.Extensions.{name}.plugin").main
		except ImportError:
			self.session.open(MessageBox, _("The plugin '%s' is not installed.") % name, type=MessageBox.TYPE_INFO, timeout=5)
			return
		main(session=self.session, service=self.session.nav.getCurrentlyPlayingServiceReference())

	def startTeletext(self):
		# "break" action, ignored after the "long" action of the same key
		if not self.skipTeletext and self.infobar.teletext_plugin:
			self.infobar.teletext_plugin(session=self.session, service=self.session.nav.getCurrentService())
		self.skipTeletext = False

	def showDebugInfo(self):
		from .debuginfo import debugInfo
		self.session.open(MessageBox, debugInfo(self), type=MessageBox.TYPE_INFO, timeout=120)
