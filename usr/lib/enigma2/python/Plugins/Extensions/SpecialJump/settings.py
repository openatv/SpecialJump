# The settings of the plugin. Loaded at the start of enigma2, so nothing else is imported here.
from os import listdir
from os.path import dirname

from Components.config import config, ConfigInteger, ConfigSelection, ConfigSubsection, ConfigText, ConfigYesNo

from . import _

POSITIONS = {"bar": (70, 600), "zap": (50, 500), "subs": (965, 30), "zapspeed": (30, 30), "audio": (30, 30), "audioVolume": (30, 95)}  # for 1280x720
DEFAULT_KEYMAP = "keymap_FastZap_only.xml"  # does not change any key


def jumpText(seconds):
	sign = "-" if seconds < 0 else "+" if seconds else ""
	minutes, seconds = divmod(abs(seconds), 60)
	hours, minutes = divmod(minutes, 60)
	return f"{sign}{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{sign}{minutes}:{seconds:02d}"


def jumpChoices():
	steps = [*range(1, 11), 12, *range(15, 60, 5), *range(60, 120, 10), *range(120, 180, 15), *range(180, 300, 30), *range(300, 900, 60), 900, 1200, 1500, 1800, 2400, 3000, 3600]
	return [(str(x), jumpText(x)) for x in [-step for step in reversed(steps)] + [0] + steps]


def milliseconds(*values):
	return [(str(x), f"{x / 1000:g}s") for x in values]


def minuteChoices(*values):
	return [(str(x * 60000), f"{x}min") for x in values]


def keymapFiles():
	# Also keymaps the user has added: every keymap_*.xml in the directory of the plugin.
	try:
		files = sorted(x for x in listdir(dirname(__file__)) if x.startswith("keymap_") and x.endswith(".xml"))
	except OSError:
		files = []
	return files if DEFAULT_KEYMAP in files else [DEFAULT_KEYMAP] + files


def createSettings():
	jumps = jumpChoices()
	jumpActions = [("nothing", _("do nothing"))] + [(f"audio{x}", _("change to audio track %d") % x) for x in range(1, 5)] + [(f"sub{x}", _("activate subtitle track %d") % x) for x in range(1, 5)]
	timeouts = milliseconds(500, 1000, 1500, 2000, 2500, 3000, 4000, 5000)
	timeshiftEnd = milliseconds(1000, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000)
	protect = [("-1", _("no protection, always zap"))] + milliseconds(5000, 10000, 20000, 30000) + minuteChoices(1, 2, 5, 10, 15, 30, 60)
	speedLimits = [("0", _("no limit"))] + milliseconds(60, 70, 80, 90, 100, 120, 150, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1500, 2000)
	volumes = [("no_change", _("no change"))] + [(str(x), str(x)) for x in (0, 1, 2, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100)]
	noInfobox = ("off", _("no infobox"))
	singleLine = ("single_line", _("single line"))
	linePerTrack = ("line_per_track", _("one line per track"))
	toggleModes = [("12noff", _("1-2-n-off-1-2-n-off")), ("onoff", _("on-off-on-off"))]
	anchors = [("top", _("top")), ("bottom", _("bottom"))]
	noMute = [("0", _("no mute"))] + timeouts

	sj = config.plugins.SpecialJump = ConfigSubsection()
	sj.enable = ConfigYesNo(default=True)
	sj.mainmenu = ConfigYesNo(default=False)
	sj.debugEnable = ConfigYesNo(default=False)
	sj.keymapFile = ConfigSelection([(x, x) for x in keymapFiles()], default=DEFAULT_KEYMAP)

	# Infobar
	sj.show_infobar = ConfigYesNo(default=True)
	sj.show_infobar_on_jumpPreviousNextMark = ConfigSelection([("yes", _("Yes")), ("default", _("default"))], default="default")
	sj.bar_pos_overwrite_skin = ConfigYesNo(default=False)

	# Programmable jumps
	for number, default in enumerate(("-15", "15", "-30", "30", "-15", "15", "-30", "30"), 1):
		setattr(sj, f"jump{number}", ConfigSelection(jumps, default=default))
		setattr(sj, f"jump{number}action", ConfigSelection(jumpActions, default="nothing"))
	sj.jumpMuteTime_ms = ConfigSelection(noMute, default="0")

	# Special jump. For patent reasons the distances should not be halved from one jump to the next,
	# as in 4:00, 2:00, 1:00, 0:30, 0:15, 0:08, 0:04, 0:02 ("binary search").
	for number, default in enumerate((131, 11, 101, 21, 91, 51, 11, 7)):
		setattr(sj, f"specialJump{number}", ConfigInteger(default=default, limits=(1, 999)))
	for number, default in enumerate((60, 15, 15, 15, 15, 15, 15, 15)):
		setattr(sj, f"specialJump2_{number}", ConfigInteger(default=default, limits=(1, 999)))
	sj.smallSpecialJumpStart = ConfigSelection([(str(x), str(x)) for x in range(1, 8)], default="3")
	sj.EnableSpecialJump2 = ConfigYesNo(default=False)
	sj.specialJumpTimeout_ms = ConfigSelection(timeouts, default="2500")
	sj.specialJumpMuteTime_ms = ConfigSelection(noMute, default="0")
	sj.timeshiftSettle_ms = ConfigSelection([("0", _("no delay"))] + milliseconds(300, 500, 700, 1000, 1500), default="0")

	# Positions in pixels of the desktop, see scalePositions
	for name, (x, y) in POSITIONS.items():
		setattr(sj, f"{name}_x", ConfigInteger(default=x, limits=(0, 3839)))
		setattr(sj, f"{name}_y", ConfigInteger(default=y, limits=(0, 2159)))
	for name in ("subs", "zapspeed", "audio"):
		setattr(sj, f"{name}_anchor", ConfigSelection(anchors, default="top"))

	# Zap
	sj.zapSpeedLimit_ms = ConfigSelection(speedLimits, default="0")
	sj.zapFromTimeshiftTime_ms = ConfigSelection([("0", _("never zap"))] + timeouts, default="2000")
	sj.zapFromTimeshiftMessageTime_ms = ConfigSelection([("0", _("no message"))] + timeouts, default="1000")
	sj.zapAfterTSstopTime_ms = ConfigSelection(timeshiftEnd, default="5000")
	sj.blockZapAfterTSliveTime_ms = ConfigSelection(timeshiftEnd, default="5000")
	sj.zapP_ProtectTimeshiftBuffer_ms = ConfigSelection(protect, default="5000")
	sj.zapM_ProtectTimeshiftBuffer_ms = ConfigSelection(protect, default="1800000")
	sj.zap_ProtectOnlyWhenBlanked = ConfigYesNo(default=False)

	# Subtitles, audio and LCD
	sj.subToggleMode_single = ConfigSelection(toggleModes, default="onoff")
	sj.subToggleMode_multi = ConfigSelection(toggleModes, default="12noff")
	sj.subToggleVerbosity = ConfigSelection([noInfobox, singleLine, linePerTrack], default="line_per_track")
	sj.subToggleTimeout_ms = ConfigSelection(timeouts, default="1000")
	sj.audioToggleVerbosity = ConfigSelection([noInfobox, singleLine, linePerTrack], default="line_per_track")
	sj.audioToggleTimeout_ms = ConfigSelection(timeouts, default="1000")
	sj.audioVolumeVerbosity = ConfigSelection([noInfobox, singleLine], default="single_line")
	sj.audioVolumeTimeout_ms = ConfigSelection(timeouts, default="1000")
	sj.audioVolumeTVorTSvideo = ConfigSelection(volumes, default="no_change")
	for number in range(1, 5):
		setattr(sj, f"audioVolumeNonTSVideoTrack{number}", ConfigSelection(volumes, default="no_change"))
	sj.audioVolumeMuteDuringJump = ConfigSelection(volumes, default="0")
	sj.LCDonOnEventChange = ConfigYesNo(default=True)

	# Hidden directories of EMC
	sj.EMCdirsHideOnPowerup = ConfigYesNo(default=False)
	sj.EMCdirsShowWindowTitle = ConfigText(default=_("EMC parental control"))
	sj.EMCdirsShowText = ConfigText(default=_("Enter PIN to show EMC hidden dirs"))
	sj.EMCdirsShowPin = ConfigInteger(default=0, limits=(0, 9999))

	# Fast zap
	sj.fastZapEnable = ConfigYesNo(default=True)
	sj.fastZapMethod = ConfigSelection([("pip", _("Picture in Picture (debug only)")), ("pip_hidden", _("Picture in Picture, hidden (not recommended)")), ("record", _("fake recording"))], default="record")
	sj.fastZapBothDirections = ConfigYesNo(default=False)
	sj.fastZapRelease_ms = ConfigSelection([("0", _("never"))] + minuteChoices(1, 2, 5, 10, 15, 30, 60), default="0")
	sj.preloadIfSameTSID = ConfigYesNo(default=True)
	sj.disablePreloadIPTV = ConfigYesNo(default=False)
	sj.fastZapBenchmarkMode = ConfigSelection([("random", _("random")), ("random_stop", _("random, stop at error")), ("false", _("No")), ("just_zap", _("just zap")), ("just_zap_stop", _("just zap, stop at error"))], default="false")
	sj.fastZapBenchmarkTime_ms = ConfigInteger(default=6000, limits=(1, 99999))
	sj.zapspeed_enable = ConfigYesNo(default=False)
	sj.zapspeedMeasureTimeout_ms = ConfigInteger(default=5500, limits=(1, 99999))
	sj.zapspeedVerbosity = ConfigSelection([noInfobox, singleLine, ("line_per_track", _("full statistics"))], default="line_per_track")
	sj.zapspeedTimeout_ms = ConfigSelection(timeouts, default="3000")

	# Open and closed sections of the settings
	for name in ("General", "Keymap", "FastZap", "Infobar", "SpecialJump", "SpecialJump2", "FixedJump", "DualZap", "SubsAudio", "AudioVolumes", "LCDBrightness"):
		setattr(sj, f"showSettings{name}", ConfigSelection([("show", _("show")), ("hide", _("hide"))], default="hide"))
	return sj


def scalePositions(width, height):
	# Called when a skin is loaded, at the start and after a change of the skin. A position the user has set stays as it is.
	for name, defaults in POSITIONS.items():
		for axis, default, size, base in (("x", defaults[0], width, 1280), ("y", defaults[1], height, 720)):
			position = getattr(cfg, f"{name}_{axis}")
			position.default = round(default * size / base)
			if position.saved_value is None:
				position.value = position.loadValue = position.default


def debug(*args):
	if cfg.debugEnable.value:
		print("[SpecialJump]", *args)


cfg = createSettings()
