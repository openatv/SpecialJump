from Components.ActionMap import HelpableActionMap
from Components.ScrollLabel import ScrollLabel
from Components.Sources.StaticText import StaticText
from Screens.Screen import Screen

from . import _, __version__
from .settings import cfg


class SpecialJumpAbout(Screen):  # looks like the information screens of the skin
	skin = """
	<screen name="SpecialJump_About" position="center,center" size="980,570" resolution="1280,720">
		<widget name="information" position="10,10" size="e-20,e-70" font="Regular;20" split="1" colposition="240" dividechar="|" />
		<widget source="key_red" render="Label" position="10,e-50" size="180,40" backgroundColor="key_red" font="Regular;20" foregroundColor="key_text" halign="center" valign="center" />
	</screen>"""

	def __init__(self, session):
		Screen.__init__(self, session, enableHelp=True)
		self.skinName = ["SpecialJump_About", "Information"]
		self.setTitle(_("About SpecialJump"))
		self["key_red"] = StaticText(_("Close"))
		self["information"] = ScrollLabel(self.information())
		self["actions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions", "DirectionActions"], {
			"ok": (self.close, _("Close")),
			"cancel": (self.close, _("Close")),
			"red": (self.close, _("Close")),
			"up": (self["information"].pageUp, _("Move up a screen")),
			"down": (self["information"].pageDown, _("Move down a screen")),
			"left": (self["information"].pageUp, _("Move up a screen")),
			"right": (self["information"].pageDown, _("Move down a screen"))
		}, prio=0)

	def information(self):
		def line(title, text):
			return f"{title}:|{text}"

		return "\n".join([
			_("Fast manual skipping of commercials, and more..."),
			"",
			line(_("Version"), __version__),
			line(_("Active keymap"), self.activeKeymap()),
			"",
			line(_("Author"), "Fischreiher"),
			line(_("Special thanks to"), "Dr.Best (Quickbutton)"),
			"|Emanuel (MultiQuickButton)",
			"|vlamo (Record Infobar)",
			"|StarStb (ExecuteOnPowerEvent)",
			"",
			line(_("Source code"), "github.com/openatv/SpecialJump"),
			line(_("Forum"), "www.opena.tv/viewtopic.php?t=6240"),
			"",
			# The text of the license in plugin.py, not translated.
			"This plugin is free software, you are allowed to modify it (if you keep the license), but you are not allowed to distribute/publish it without source code (this version and your modifications). This means you also have to distribute source code of your modifications."
		])

	def activeKeymap(self):
		if not cfg.enable.value:
			return _("none, the plugin is switched off")
		from .hooks import sj
		return (sj and sj.activeKeymap) or _("none")
