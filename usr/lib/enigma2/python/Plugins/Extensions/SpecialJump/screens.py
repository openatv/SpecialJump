# The small windows of the plugin. The skins are drawn for 1280x720, enigma2 scales them to the resolution of the active skin.
# The names of the screens are used by other skins.
from enigma import ePoint, eSize, getDesktop

from Components.Label import Label
from Components.ServicePosition import ServicePositionGauge
from Screens.Screen import Screen

from . import _
from .settings import cfg

NO_POSITION = (666, 333)  # A screen at this position is moved to the position of the settings.


class Window(Screen):
	def __init__(self, session, name, position, labels):
		Screen.__init__(self, session)
		self.skinName = [f"SpecialJump_{name}"]
		self.position = position
		self.labels = labels
		for label in labels:
			self[label] = Label("")
		self.onLayoutFinish.append(self.checkPosition)

	def checkPosition(self):
		self.movable = False  # also called after a change of the skin
		position = self.instance.position()
		desktop = getDesktop(0).size()
		for width, height in ((1280, 720), (desktop.width(), desktop.height())):
			if abs(position.x() - NO_POSITION[0] * width / 1280) <= 2 and abs(position.y() - NO_POSITION[1] * height / 720) <= 2:
				self.movable = True

	def moveTo(self, x, y):
		desktop = getDesktop(0).size()
		size = self.instance.size()
		self.instance.move(ePoint(max(0, min(x, desktop.width() - size.width())), max(0, min(y, desktop.height() - size.height()))))

	def moveToSettings(self):
		self.moveTo(getattr(cfg, f"{self.position}_x").value, getattr(cfg, f"{self.position}_y").value)


# The common part of the skins of both windows for the jumps
JUMP_SKIN = """
	<screen name="SpecialJump_%s" title="SpecialJump InfoBar" flags="wfNoBorder" position="666,333" size="1135,%d" resolution="1280,720" zPosition="1" backgroundColor="#20000000">
		<widget source="session.CurrentService" render="Label" position="10,12" size="150,30" font="Regular;22" halign="left" valign="center" backgroundColor="#20000000" transparent="1">
			<convert type="ServicePosition">Remaining</convert>
		</widget>
		<widget name="SJJumpTime" position="392,12" size="350,30" font="Regular;24" halign="center" valign="center" backgroundColor="#20000000" transparent="1" />
		<widget source="session.CurrentService" render="Label" position="855,12" size="125,30" font="Regular;22" halign="right" valign="center" backgroundColor="#20000000" transparent="1">
			<convert type="ServicePosition">Position</convert>
		</widget>
		<eLabel text="/" position="980,12" size="20,30" font="Regular;22" halign="center" valign="center" backgroundColor="#20000000" transparent="1" />
		<widget source="session.CurrentService" render="Label" position="1000,12" size="125,30" font="Regular;22" halign="left" valign="center" backgroundColor="#20000000" transparent="1">
			<convert type="ServicePosition">Length</convert>
		</widget>"""


class JumpWindow(Window):
	def __init__(self, session, name):
		Window.__init__(self, session, name, "bar", ["SJJumpTime"])

	def showJump(self, jumpTime):
		if isinstance(jumpTime, int):
			minutes, seconds = divmod(abs(jumpTime), 60)
			jumpTime = f"{'-' if jumpTime < 0 else '+'}{minutes}:{seconds:02d}"
			jumpTime = _("jump %s") % jumpTime
		self["SJJumpTime"].setText(jumpTime)
		if self.movable or cfg.bar_pos_overwrite_skin.value:
			self.moveToSettings()
		self.show()


class SpecialJumpInfoBar(JumpWindow):
	skin = JUMP_SKIN % ("SpecialJumpInfoBar", 70) + """
		<eLabel position="10,49" size="1115,8" backgroundColor="#00404040" />
		<widget source="session.CurrentService" render="Progress" position="10,49" size="1115,8" foregroundColor="#00e08020" zPosition="1" transparent="1">
			<convert type="ServicePosition">Position</convert>
		</widget>
	</screen>"""

	def __init__(self, session):
		JumpWindow.__init__(self, session, "SpecialJumpInfoBar")


class SpecialJumpInfoBarCuts(JumpWindow):
	skin = JUMP_SKIN % ("SpecialJumpInfoBarCuts", 75) + """
		<widget name="Timeline" position="10,47" size="1115,20" pointer="skin_default/position_arrow.png:3,5" backgroundColor="#00404040" foregroundColor="#00e08020" />
	</screen>"""

	def __init__(self, session):
		JumpWindow.__init__(self, session, "SpecialJumpInfoBarCuts")
		self["Timeline"] = ServicePositionGauge(session.nav)


class ZapMessage(Window):
	skin = """
	<screen name="SpecialJump_ZapMessage" title="SpecialJump" flags="wfNoBorder" position="666,333" size="500,50" resolution="1280,720" zPosition="1" backgroundColor="#20000000">
		<widget name="ZapMessageText" position="10,5" size="480,40" font="Regular;24" halign="center" valign="center" backgroundColor="#20000000" transparent="1" />
	</screen>"""

	def __init__(self, session):
		Window.__init__(self, session, "ZapMessage", "zap", ["ZapMessageText"])

	def showMessage(self, text):
		self["ZapMessageText"].setText(text)
		if self.movable:
			self.moveToSettings()
		self.show()


class AudioSubsInfobox(Window):  # screenType: Audio, Subs, Volume or Zapspeed
	skin = """
	<screen name="SpecialJump_AudioSubsInfobox" title="SpecialJump AudioSubsInfobox" flags="wfNoBorder" position="666,333" size="450,24" resolution="1280,720" zPosition="1" backgroundColor="#20000000">
		<widget name="number" position="5,2" size="35,20" font="Regular;18" halign="right" backgroundColor="#20000000" transparent="1" />
		<widget name="description" position="50,2" size="130,20" font="Regular;18" halign="left" backgroundColor="#20000000" transparent="1" />
		<widget name="language" position="185,2" size="210,20" font="Regular;18" halign="left" backgroundColor="#20000000" transparent="1" />
		<widget name="selected" position="400,2" size="45,20" font="Regular;18" halign="left" backgroundColor="#20000000" transparent="1" />
	</screen>"""

	def __init__(self, session, screenType):
		Window.__init__(self, session, f"AudioSubsInfobox_{screenType}", "", ["number", "description", "language", "selected"])
		self.border = 0
		self.onLayoutFinish.append(self.layoutFinished)

	def layoutFinished(self):
		for label in self.labels:
			self[label].instance.setNoWrap(1)
		self.width = self.instance.size().width()
		self.lineHeight = self["description"].instance.size().height()
		self.border = max(0, self.instance.size().height() - self.lineHeight)

	def showStreams(self, streams, selected, verbosity, position, anchor="top"):
		if verbosity == "single_line":
			streams = [streams[selected]] if 0 <= selected < len(streams) else [(" ", _("off"), " ", " ")]
		for index, label in enumerate(self.labels):
			self[label].setText("\n".join(str(stream[index]) for stream in streams))
		height = self.lineHeight
		if len(streams) > 1:
			height = max(height, self["description"].instance.calculateSize().height())
			height += height // (len(streams) * 3)  # the last line must not be cut off
		for label in self.labels:
			self[label].instance.resize(eSize(self[label].instance.size().width(), height))
		self.instance.resize(eSize(self.width, height + self.border))
		x, y = (getattr(cfg, f"{position}_{axis}").value for axis in "xy")
		if anchor == "bottom":  # the position is the one of a single line at the bottom
			y -= height - self.lineHeight
		self.moveTo(x, y)
		self.show()
