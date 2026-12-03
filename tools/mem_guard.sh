#!/bin/zsh
# Pause (SIGSTOP) low-priority jobs when memory gets tight; resume (SIGCONT) when it recovers.
# Never kills anything. Log: logs/mem.log
cd ~/SI
LOW="26_coherence.py|22_surface_water.py|23_soil_moisture.py"
paused=0
while true; do
  free=$(memory_pressure | awk -F': ' '/free percentage/ {gsub("%","",$2); print $2}')
  swap=$(sysctl -n vm.swapusage | awk '{print $6}')
  echo "$(date '+%m-%d %H:%M') free ${free}% swap_used ${swap} paused=${paused}" >> logs/mem.log
  if [[ $free -lt 15 && $paused -eq 0 ]]; then
    pkill -STOP -f "$LOW" && paused=1 && echo "$(date '+%H:%M') PAUSED low-priority jobs" >> logs/mem.log
  elif [[ $free -gt 30 && $paused -eq 1 ]]; then
    pkill -CONT -f "$LOW"; paused=0; echo "$(date '+%H:%M') RESUMED" >> logs/mem.log
  fi
  [[ -f logs/STOP_MEM_GUARD ]] && pkill -CONT -f "$LOW" && exit 0
  sleep 120
done
