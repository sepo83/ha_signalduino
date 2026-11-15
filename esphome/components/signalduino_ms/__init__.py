"""SignalDuino MS formatter for ESPHome raw receiver timings."""

from esphome import automation
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import remote_base, remote_receiver
from esphome.const import CONF_ID, CONF_TRIGGER_ID

CODEOWNERS = []
DEPENDENCIES = ["remote_receiver"]
AUTO_LOAD = ["remote_base"]

CONF_ON_MESSAGE = "on_message"

signalduino_ms_ns = cg.esphome_ns.namespace("signalduino_ms")
SignalDuinoMSComponent = signalduino_ms_ns.class_(
    "SignalDuinoMSComponent", cg.Component, remote_base.RemoteReceiverListener
)
MSMessageTrigger = signalduino_ms_ns.class_(
    "MSMessageTrigger", automation.Trigger.template(cg.std_string)
)

CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(SignalDuinoMSComponent),
        cv.Required(remote_base.CONF_RECEIVER_ID): cv.use_id(
            remote_receiver.RemoteReceiverComponent
        ),
        cv.Optional(CONF_ON_MESSAGE): automation.validate_automation(
            {
                cv.GenerateID(CONF_TRIGGER_ID): cv.declare_id(MSMessageTrigger),
            }
        ),
    }
).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await remote_base.register_listener(var, config)

    for automation_config in config.get(CONF_ON_MESSAGE, []):
        trigger = cg.new_Pvariable(automation_config[CONF_TRIGGER_ID])
        cg.add(var.add_message_trigger(trigger))
        await automation.build_automation(
            trigger, [(cg.std_string, "x")], automation_config
        )