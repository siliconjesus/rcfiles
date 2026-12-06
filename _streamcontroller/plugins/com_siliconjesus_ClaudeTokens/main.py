import os
import sys

from src.backend.PluginManager.PluginBase import PluginBase
from src.backend.PluginManager.ActionHolder import ActionHolder
from src.backend.DeckManagement.InputIdentifier import Input
from src.backend.PluginManager.ActionInputSupport import ActionInputSupport

sys.path.append(os.path.dirname(__file__))
from .actions.TokenMonitor import TokenMonitor
from .actions.PageNav import PageUp, PageHome, PageDown
from .actions.GPU import GPUGraph, GPUTemp, VRAM


class ClaudeTokensPlugin(PluginBase):
    def __init__(self):
        super().__init__()
        self.add_action_holder(ActionHolder(
            plugin_base=self,
            action_base=TokenMonitor,
            action_id_suffix="TokenMonitor",
            action_name="Claude Token Monitor",
            action_support={
                Input.Key: ActionInputSupport.SUPPORTED,
                Input.Dial: ActionInputSupport.UNTESTED,
                Input.Touchscreen: ActionInputSupport.UNTESTED,
            },
        ))
        for cls, suffix, name in ((PageUp, "PageUp", "Page Up"),
                                  (PageHome, "PageHome", "Home Page"),
                                  (PageDown, "PageDown", "Page Down"),
                                  (GPUGraph, "GPUGraph", "GPU Graph"),
                                  (GPUTemp, "GPUTemp", "GPU Temp"),
                                  (VRAM, "VRAM", "GPU VRAM")):
            self.add_action_holder(ActionHolder(
                plugin_base=self,
                action_base=cls,
                action_id_suffix=suffix,
                action_name=name,
                action_support={
                    Input.Key: ActionInputSupport.SUPPORTED,
                    Input.Dial: ActionInputSupport.UNTESTED,
                    Input.Touchscreen: ActionInputSupport.UNTESTED,
                },
            ))
        self.register(
            plugin_name="Claude Tokens",
            github_repo="https://github.com/siliconjesus/streamcontroller-claude-tokens",
            plugin_version="1.0.0",
            app_version="1.5.0-beta",
        )
