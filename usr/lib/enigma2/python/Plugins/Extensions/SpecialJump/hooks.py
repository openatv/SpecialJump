# Connects the plugin with enigma2: actions for the keymaps, zapping and the start of the session.
from Components.ActionMap import HelpableActionMap
from Screens.ChannelSelection import ChannelSelection
from Screens.InfoBarGenerics import InfoBarChannelSelection, InfoBarCueSheetSupport, InfoBarEPG, InfoBarPlugins, InfoBarShowMovies
from Tools.BoundFunction import boundFunction

from . import _
from .settings import debug

sj = None  # the instance of SpecialJump
base = {}  # the replaced functions of enigma2

# Actions of the keymaps in both contexts: name: (help text, function of SpecialJump, arguments)
ACTIONS = {
	"specialjump_forwards": (_("SpecialJump forwards"), "specialJump", (1, "normal")),
	"specialjump_backwards": (_("SpecialJump backwards"), "specialJump", (-1, "normal")),
	"specialjump_forwards_small": (_("SpecialJump forwards small"), "specialJump", (1, "small")),
	"specialjump_backwards_small": (_("SpecialJump backwards small"), "specialJump", (-1, "small")),
	"specialjump_channelDown": (_("P-: combined pause and zap function"), "channelDown", ()),
	"specialjump_channelUp": (_("P+: combined play and zap function"), "channelUp", ()),
	"specialjump_jumpPreviousMark": (_("Jump to previous mark"), "jumpMark", (-1,)),
	"specialjump_jumpNextMark": (_("Jump to next mark"), "jumpMark", (1,)),
	"specialjump_toggleMark": (_("Toggle mark"), "toggleMark", (InfoBarCueSheetSupport.CUT_TYPE_MARK,)),
	"specialjump_toggleMarkIn": (_("Toggle mark in"), "toggleMark", (InfoBarCueSheetSupport.CUT_TYPE_IN,)),
	"specialjump_toggleMarkOut": (_("Toggle mark out"), "toggleMark", (InfoBarCueSheetSupport.CUT_TYPE_OUT,)),
	"specialjump_callMovieCut": (_("Call the plugin MovieCut"), "callPlugin", ("MovieCut",)),
	"specialjump_callCutListEditor": (_("Call the plugin CutListEditor"), "callPlugin", ("CutListEditor",)),
	"specialjump_OK": (_("OK: play, without the event view"), "handleOK", ()),
	"specialjump_doNothing": (_("Do nothing"), "doNothing", ()),
	"specialjump_clearDoubleAction": (_("Avoid double actions of a key"), "clearDoubleAction", ()),
	"specialjump_toggleSubtitleTrack": (_("Toggle subtitle track"), "toggleSubtitleTrack", ()),
	"specialjump_toggleAudioTrack": (_("Toggle audio track"), "toggleAudioTrack", ()),
	"specialjump_toggleLCDBlanking": (_("Toggle LCD brightness"), "toggleLCDBlanking", ()),
	"specialjump_emcpin": (_("Enter the PIN for hidden directories of EMC"), "askEMCpin", ()),
	"specialjump_debugmessagebox": (_("Show tuner and video information"), "showDebugInfo", ()),
	"specialjump_startTeletext": (_("Start teletext"), "startTeletext", ()),
	"specialjump_toggleSubtitleTrack_skipTeletext": (_("Toggle subtitle track, skip teletext"), "toggleSubtitleTrack", (True,)),
}
ACTIONS.update({f"specialjump_jump{x}": (_("Programmable jump %d") % x, "programmableJump", (x,)) for x in range(1, 9)})
ACTIONS.update({f"specialjump_jumpkey{x}": (_("Jump or number zap, key %d") % x, "numberKey", (x,)) for x in (1, 3, 4, 6, 7, 9)})
# Only live TV and time shift
ACTIONS_TV = {f"specialjump_jumpkey{x}": (_("Number zap, key %d") % x, "numberKey", (x,)) for x in (2, 5, 8)}
ACTIONS_TV["specialjump_OKlong"] = (_("Stop time shift / show movies"), "handleOKlong", ())


def runAction(infobar, mode, function, args):
	sj.infobar = infobar  # The movie player has its own InfoBar with its own seek state.
	sj.mode = mode
	getattr(sj, function)(*args)


def addActions(infobar):
	if isinstance(infobar, InfoBarShowMovies):
		mode, context, actions = "MP", "SpecialJumpMoviePlayerActions", ACTIONS
	elif isinstance(infobar, InfoBarEPG):
		mode, context, actions = "TV", "SpecialJumpActions", ACTIONS | ACTIONS_TV
	else:
		return
	debug("actions for", mode, infobar.__class__.__name__)
	actions = {name: (boundFunction(runAction, infobar, mode, function, args), text) for name, (text, function, args) in actions.items()}
	infobar[context] = HelpableActionMap(infobar, context, actions, prio=-2)  # -2: before the SeekActions of InfoBarSeek


def pluginsInit(self):
	addActions(self)
	base["init"](self)


def zapUp(self):
	sj.zapDirection = "zapUp"
	try:
		return base["zapUp"](self)
	finally:
		sj.zapDirection = None


def zapDown(self):
	sj.zapDirection = "zapDown"
	try:
		return base["zapDown"](self)
	finally:
		sj.zapDirection = None


def zap(self, *args, **kwargs):  # used by zapUp, zapDown and the channel list, the arguments differ between the images
	sj.startZapMeasurement()
	result = base["zap"](self, *args, **kwargs)
	sj.zapped(sj.zapDirection or "zapDown")  # P+ is a good guess for the next zap
	return result


def setHistoryPath(self, *args, **kwargs):
	sj.startZapMeasurement()
	sj.stopPrediction()  # frees the tuner before the service is changed
	result = base["setHistoryPath"](self, *args, **kwargs)
	sj.zapped("zapDown")
	return result


def replace(cls, name, key, function):
	base[key] = getattr(cls, name)
	setattr(cls, name, function)


def start(session):
	global sj
	if sj:
		return
	from .controller import SpecialJump
	sj = SpecialJump(session, base)

	replace(ChannelSelection, "setHistoryPath", "setHistoryPath", setHistoryPath)
	replace(ChannelSelection, "zap", "zap", zap)
	replace(InfoBarChannelSelection, "zapUp", "zapUp", zapUp)
	replace(InfoBarChannelSelection, "zapDown", "zapDown", zapDown)
	replace(InfoBarPlugins, "__init__", "init", pluginsInit)

	navStop = session.nav.stopService

	def stopService(*args, **kwargs):  # Standby or a service scan: they need the tuner. Zapping does not come here.
		sj.stopPrediction()
		return navStop(*args, **kwargs)
	session.nav.stopService = stopService

	if not session.nav.wasTimerWakeup() or session.nav.RecordTimer.getNextRecordingTime() > session.nav.RecordTimer.getNextZapTime():
		sj.powerOn()
