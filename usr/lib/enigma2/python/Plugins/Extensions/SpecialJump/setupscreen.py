from Components.ActionMap import HelpableActionMap
from Components.config import config, configfile
from Components.Sources.StaticText import StaticText
from Screens.MessageBox import MessageBox
from Screens.Setup import Setup

from . import _, PluginLanguageDomain
from .settings import cfg

# Settings of enigma2 that are also shown by setup.xml
OTHER = (config.usage.show_infobar_on_skip, config.timeshift.showInfoBar, config.av.autovolume)


class SpecialJumpConfiguration(Setup):
	def __init__(self, session):
		Setup.__init__(self, session, "specialjump", "Extensions/SpecialJump", PluginLanguageDomain)
		self["key_info"] = StaticText(_("INFO"))
		self["infoActions"] = HelpableActionMap(self, ["InfoActions"], {"info": (self.showAbout, _("About SpecialJump"))}, prio=0)

	def showAbout(self):
		from .about import SpecialJumpAbout
		self.session.open(SpecialJumpAbout)

	def elements(self):  # also the ones of the closed sections, they are not in the list of the screen
		return [*cfg.dict().values(), *OTHER]

	def saveAll(self):
		quitData = Setup.saveAll(self)
		for element in self.elements():
			element.save()
		configfile.save()
		from .hooks import sj
		if sj:
			sj.loadSelectedKeymap()
		return quitData

	def closeConfigList(self, closeParameters=()):
		self.closeParameters = closeParameters
		if any(x.isChanged() for x in self.elements()):
			self.session.openWithCallback(self.cancelConfirm, MessageBox, self.cancelMsg, default=False, type=MessageBox.TYPE_YESNO)
		else:
			self.cancelConfirmed()

	def cancelConfirm(self, result):
		if result:
			for element in self.elements():
				element.cancel()
		Setup.cancelConfirm(self, result)
