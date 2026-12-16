"""Constants of the amaran integration."""
DOMAIN = "amaran"
CONF_NET_KEY = "net_key"
CONF_APP_KEY = "app_key"
CONF_LIGHTS = "lichter"  # stored key kept for existing entries; list of {name, adresse, mac, min_k, max_k}
OWN_ADDRESS = 0x7FF0  # our own source address in the mesh (not the phone's)
