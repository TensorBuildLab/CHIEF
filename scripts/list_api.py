import sys
sys.path.insert(0, "/srv/data1/EnergyPlus-22-2-0")
from pyenergyplus.api import EnergyPlusAPI
api = EnergyPlusAPI(); st = api.state_manager.new_state(); done=[0]
def cb(s):
    if done[0] or not api.exchange.api_data_fully_ready(s): return
    open(sys.argv[3], "wb").write(api.exchange.list_available_api_data_csv(s)); done[0]=1

api.runtime.callback_begin_system_timestep_before_predictor(st, cb)
api.runtime.set_console_output_status(st, False)
api.runtime.run_energyplus(st, ["-w", sys.argv[1], "-d", "runs/list_api_out", sys.argv[2]])
