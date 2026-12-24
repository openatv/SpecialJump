# Audio tracks, subtitles and volume.
from enigma import eDVBVolumecontrol

from Screens.InfoBarGenerics import InfoBarSubtitleSupport
from Tools.ISO639 import LanguageCodes

from . import _
from .settings import cfg

SUBTITLE_TYPES = (_("unknown"), _("embedded"), _("SSA file"), _("ASS file"), _("SRT file"), _("VOB file"), _("PGS file"))


def languageName(code):
	return _(LanguageCodes[code][0]) if code in LanguageCodes else code


class TracksMixin:
	def __init__(self):
		self.volume = eDVBVolumecontrol.getInstance()
		self.volumeBeforeMute = None
		self.lastSubtitle = 0  # for the mode "on-off"
		self.muteTimer = self.timer(self.unmute)
		self.audioTimer = self.timer(lambda: self.hideWindow("AudioSubsInfobox", "Audio"))
		self.volumeTimer = self.timer(lambda: self.hideWindow("AudioSubsInfobox", "Volume"))
		self.subtitleTimer = self.timer(lambda: self.hideWindow("AudioSubsInfobox", "Subs"))

	# Volume

	def setVolume(self, volume):
		if volume != "no_change":
			self.volume.setVolume(int(volume), int(volume))

	def mute(self, duration):
		if duration > 0:
			if self.volumeBeforeMute is None:
				self.volumeBeforeMute = self.volume.getVolume()
				self.setVolume(cfg.audioVolumeMuteDuringJump.value)
			self.muteTimer.start(duration, True)

	def unmute(self):
		if self.volumeBeforeMute is not None:
			self.setVolume(self.volumeBeforeMute)
			self.volumeBeforeMute = None

	def setFixedVolume(self):  # for boxes whose remote control changes the volume of the TV
		ref = self.session.nav.getCurrentlyPlayingServiceReference()
		if not ref:
			return
		path = ref.getPath()
		volume = "no_change"
		if not path or path.endswith(".ts"):
			volume = cfg.audioVolumeTVorTSvideo.value
		else:
			track = self.getAudioTrack()[1]
			if 0 <= track < 4:
				volume = getattr(cfg, f"audioVolumeNonTSVideoTrack{track + 1}").value
		if volume != "no_change" and int(volume) != self.volume.getVolume():
			self.setVolume(volume)
			if cfg.audioVolumeVerbosity.value != "off":
				self.window("AudioSubsInfobox", "Volume").showStreams([("", _("volume"), volume, "")], 0, "single_line", "audioVolume")
				self.volumeTimer.start(int(cfg.audioVolumeTimeout_ms.value), True)

	# Audio

	def audioTracks(self):
		service = self.session.nav.getCurrentService()
		return service and service.audioTracks()

	def getAudioTrack(self):  # number of tracks, index of the selected track or -1
		tracks = self.audioTracks()
		count = (tracks and tracks.getNumberOfTracks()) or 0
		return count, tracks.getCurrentTrack() if count else -1

	def setAudioTrack(self, track):
		if track < self.getAudioTrack()[0]:
			self.audioTracks().selectTrack(track)
			self.setFixedVolume()

	def showAudioTracks(self):
		count, selected = self.getAudioTrack()
		tracks = self.audioTracks()
		streams = []
		for index in range(count):
			info = tracks.getTrackInfo(index)
			language = " / ".join(languageName(x) for x in info.getLanguage().split("/"))
			streams.append((str(index + 1), info.getDescription() or "", language or _("undef."), "X" if index == selected else " "))
		if cfg.audioToggleVerbosity.value != "off":
			self.window("AudioSubsInfobox", "Audio").showStreams(streams, selected, cfg.audioToggleVerbosity.value, "audio", cfg.audio_anchor.value)
		self.audioTimer.start(int(cfg.audioToggleTimeout_ms.value), True)

	def toggleAudioTrack(self):
		count, selected = self.getAudioTrack()
		if count:
			self.setAudioTrack((selected + 1) % count)
			self.showAudioTracks()

	# Subtitles

	def subtitles(self):  # list of subtitles, index of the selected one or -1
		service = self.session.nav.getCurrentService()
		support = service and service.subtitle()
		subtitles = (support and support.getSubtitleList()) or []
		selected = self.infobar.selected_subtitle
		return subtitles, next((i for i, x in enumerate(subtitles) if selected and x[:4] == selected[:4]), -1)

	def setSubtitleTrack(self, track):
		subtitles, selected = self.subtitles()
		if track < len(subtitles) and track != selected:
			subtitle = None if track == -1 else subtitles[track][:4]
			self.infobar.selected_subtitle = subtitle
			InfoBarSubtitleSupport.enableSubtitle(self.infobar, subtitle)

	def showSubtitleTracks(self):
		subtitles, selected = self.subtitles()
		streams = []
		for index, subtitle in enumerate(subtitles):
			language = languageName(subtitle[4]) if len(subtitle) > 4 and subtitle[4] != "und" else _("undef.")
			if subtitle[0] == 0:
				description = "DVB"
			elif subtitle[0] == 1:
				description = _("teletext")
			elif subtitle[0] == 2 and subtitle[2] < len(SUBTITLE_TYPES):
				description = SUBTITLE_TYPES[subtitle[2]]
			else:
				description = "?"
			streams.append((index + 1, description, language, "X" if index == selected else " "))
		if cfg.subToggleVerbosity.value != "off":
			self.window("AudioSubsInfobox", "Subs").showStreams(streams, selected, cfg.subToggleVerbosity.value, "subs", cfg.subs_anchor.value)
		self.subtitleTimer.start(int(cfg.subToggleTimeout_ms.value), True)

	def toggleSubtitleTrack(self, skipTeletext=False):
		subtitles, selected = self.subtitles()
		if subtitles:
			mode = cfg.subToggleMode_multi.value if self.subtitleTimer.isActive() else cfg.subToggleMode_single.value
			if mode == "12noff":
				track = selected + 1 if selected + 1 < len(subtitles) else -1
			elif selected == -1:
				track = self.lastSubtitle if self.lastSubtitle < len(subtitles) else 0
			else:
				self.lastSubtitle = selected
				track = -1
			self.setSubtitleTrack(track)
			self.showSubtitleTracks()
		if skipTeletext:
			self.skipTeletext = True
