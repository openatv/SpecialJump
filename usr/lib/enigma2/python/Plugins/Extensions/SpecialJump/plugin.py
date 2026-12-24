# SpecialJump by Fischreiher
#
# Special thanks to Dr.Best (Quickbutton)
# Special thanks to Emanuel (MultiQuickButton)
# Special thanks to vlamo   (Record Infobar)
# Special thanks to StarStb (ExecuteOnPowerEvent)
#
# This plugin is free software, you are allowed to
# modify it (if you keep the license),
# but you are not allowed to distribute/publish
# it without source code (this version and your modifications).
# This means you also have to distribute
# source code of your modifications.

from Plugins.Plugin import PluginDescriptor

from . import _
from .settings import cfg


def sessionStart(reason, session=None, **kwargs):
	if reason == 0 and session and cfg.enable.value:
		from .hooks import start  # Not loaded when the plugin is switched off.
		start(session)


def setup(session, **kwargs):
	from .setupscreen import SpecialJumpConfiguration  # Only loaded when the settings are opened.
	session.open(SpecialJumpConfiguration)


def menu(menuid, **kwargs):
	return [("SpecialJump", setup, "SpecialJump_menu", 55)] if menuid == "mainmenu" else []


def Plugins(**kwargs):
	description = _("Fast manual skipping of commercials, and more...")
	plugins = [
		PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=sessionStart),
		PluginDescriptor(name="SpecialJump", description=description, where=PluginDescriptor.WHERE_PLUGINMENU, icon="SpecialJump.png", fnc=setup),
		PluginDescriptor(name="SpecialJump", description=description, where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=setup)
	]
	if cfg.mainmenu.value:
		plugins.append(PluginDescriptor(name="SpecialJump", description=description, where=PluginDescriptor.WHERE_MENU, fnc=menu))
	return plugins
