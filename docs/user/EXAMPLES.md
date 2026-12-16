# Automation Examples

## Wake the Streamer on a Specific Input

Selecting a source while the streamer is in network standby automatically wakes it and switches to that input:

```yaml
action: media_player.select_source
target:
  entity_id: media_player.sda200_salon
data:
  source: Optical 1
```

## Put the Streamer into Network Standby at Bedtime

```yaml
alias: Turn off ATOLL streamer at night
triggers:
  - trigger: time
    at: "23:30:00"
actions:
  - action: media_player.turn_off
    target:
      entity_id: media_player.sda200_salon
```

## Set Startup Volume When Turning On

```yaml
alias: Set default ATOLL volume
triggers:
  - trigger: state
    entity_id: media_player.sda200_salon
    from: "off"
actions:
  - action: media_player.volume_set
    target:
      entity_id: media_player.sda200_salon
    data:
      volume_level: 0.20
```
