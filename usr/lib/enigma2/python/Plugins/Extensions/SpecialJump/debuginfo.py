# The text of the debug message box: tuners, recordings, hard disks and video format.
from string import ascii_uppercase

from enigma import iServiceInformation, pNavigation

from Components.Harddisk import harddiskmanager
from Components.NimManager import nimmanager
from ServiceReference import ServiceReference

from . import _
from .fastzap import isIPTV

TYPES = (
	(pNavigation.isRealRecording, "Recording"),
	(pNavigation.isStreaming, "Streaming"),
	(pNavigation.isPseudoRecording, "PseudoRec"),
	(pNavigation.isUnknownRecording, "Unknown"),
	(pNavigation.isFromTimer, "FromTimer"),
	(pNavigation.isFromInstantRecording, "InstantRec"),
	(pNavigation.isFromEPGrefresh, "EPGrefresh"),
	(pNavigation.isFromSpecialJumpFastZap, "SJFastZap")
)


def readProc(name, base=16):
	try:
		with open(f"/proc/stb/{name}") as fd:
			text = fd.read().strip()
		return int(text, base) if base else text
	except (OSError, ValueError):
		return "?"


def tunerName(slot):
	return ascii_uppercase[slot] if slot is not None and 0 <= slot < len(ascii_uppercase) else _("none")


def channel(ref):
	name = ServiceReference(ref).getServiceName() or _("unknown service")
	return name, f"({ref.getUnsignedData(4):04x},{ref.getUnsignedData(2):04x})"  # namespace, TSID


def debugInfo(sj):
	nav = sj.session.nav
	lines = []
	service = nav.getCurrentService()
	ref = nav.getCurrentlyPlayingServiceReference()
	if sj.mode == "TV" and service and ref:
		if isIPTV(ref):
			lines.append(_("Live TV is IPTV"))
		else:
			frontend = service.frontendInfo()
			data = (frontend and frontend.getFrontendData()) or {}
			name, ids = channel(ref)
			lines.append(_("Live TV: %s, tuner %s") % (name, tunerName(data.get("tuner_number"))) + f" {ids}")
		lines.append("")

	recordings = nav.getRecordingsServicesAndTypesAndSlotIDs()
	lines.append(_("Active recordings: %d") % len(recordings))
	for recording, recType, slot in (x[:3] for x in recordings):
		name, ids = channel(ServiceReference(recording).ref)
		types = " ".join(text for flag, text in TYPES if recType & int(flag))
		lines.append(_("Recording: %s (%s), tuner %s") % (name, types, tunerName(slot)) + f" {ids}")
	lines += [
		"",
		_("Tuners used by other recordings: %d") % sj.usedTuners(),
		_("Other active recordings: %d") % len(sj.activeRecordings()),
		_("Tuners installed: %d") % len(nimmanager.nim_slots),
		_("Tuners available for SpecialJump: %d") % sj.freeTuners(),
		""
	]
	lines += [_("Hard disk %s: %s") % (hdd[1].getDeviceName(), _("sleeping") if hdd[1].isSleeping() else _("active")) for hdd in harddiskmanager.HDDList()]
	lines.append("")
	info = service and service.info()
	if info:
		scan = "p" if info.getInfo(iServiceInformation.sProgressive) == 1 else "i"
		lines.append(_("Video content:") + f" {info.getInfo(iServiceInformation.sVideoWidth)}x{info.getInfo(iServiceInformation.sVideoHeight)}{scan} {(info.getInfo(iServiceInformation.sFrameRate) + 500) // 1000}Hz")
	scan = "p" if readProc("vmpeg/0/progressive") == 1 else "i"
	lines.append(f"/proc/stb/vmpeg/0: {readProc('vmpeg/0/xres')}x{readProc('vmpeg/0/yres')}{scan} / {readProc('vmpeg/0/framerate', 10)}")
	lines.append(f"/proc/stb/video/videomode={readProc('video/videomode', 0)}")
	return "\n".join(lines)
