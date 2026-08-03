# -*- mode: ruby -*-
# vi: set ft=ruby :

Vagrant.configure("2") do |config|
  # Management/provisioning/scheduler node
  config.vm.define "sms", primary: true do |sms|
    sms.vm.box = "bento/rockylinux-9"
    sms.vm.hostname = "sms"
    sms.vm.network "private_network" # IP and netmask are ignored here
    sms.vm.provider "vmware_desktop" do |v|
      v.vmx["ethernet1.vnet"] = "vmnet2"
      v.vmx["ethernet1.connectiontype"] = "custom"
      v.vmx["memsize"] = "1024"
      v.vmx["ethernet1.pcislotnumber"] = "224"
    end

    sms.vm.provision "shell", inline: <<-SHELL
      TZ=America/Chicago
      # Set timezone to avoid chrony issue
      timedatectl set-timezone $TZ
      date
      # Configure default network interface
      DEFAULT_NETDEV=$(ip route show default | awk '{print $5}')
      FALLBACK_DNS=149.149.5.21
      nmcli con mod ${DEFAULT_NETDEV} ipv4.dns "${FALLBACK_DNS}" ipv4.ignore-auto-dns yes ; nmcli dev reapply ${DEFAULT_NETDEV}
      # Configure internal network interface
      INTERNAL_NETDEV=$(ip link | grep BROADCAST | grep -v ${DEFAULT_NETDEV} | awk '{print $2}' | sed 's/://g') # only works correctly when there are exactly 2 normal (broadcast-style) interfaces
      nmcli con add type ethernet ifname ${INTERNAL_NETDEV} con-name "hpc" ip4 172.16.0.1/16
      nmcli con up hpc

      # Prepare OpenHPC installation
      dnf -y install http://repos.openhpc.community/OpenHPC/3/EL_9/$(arch)/ohpc-release-3-1.el9.$(arch).rpm
      crb enable
      dnf -y install docs-ohpc
      for p in input.local $(arch)/warewulf/slurm/recipe.sh; do
          cp -p /opt/ohpc/pub/doc/recipes/rocky9/${p} ~
      done

      # provide defaults for input.local: network interface, default gateway, node count, node config, IPMI
      cat > ~/overrides.local <<EOD
export sms_eth_internal=${INTERNAL_NETDEV}
export ipv4_gateway=172.16.0.1
export provision_wait=1
export update_slurm_nodeconfig=1
export compute_prefix=c
export num_computes=1
# don't forget to escape interal variables nested in values
export slurm_node_config="NodeName=\\${compute_prefix}[1-\\${num_computes}] CPUs=2 State=UNKNOWN"
export has_ipmi=0
export enable_nhc=0
EOD

      # Fix recipe.sh: fix node time sync, remove extra sleep at end
      perl -pi.bak -e \
          "
          s#systemctl restart chronyd#systemctl restart chronyd ; dnf -y install examples-ohpc ; echo 'makestep 1.0 3' >> /opt/ohpc/pub/examples/chrony.conf.ww#g;
          s#dnf -y install lmod-defaults-gnu15-openmpi5-ohpc##g;
          " \
          ~/recipe.sh

      # Run installation recipe
      . ~/overrides.local
      OHPC_INPUT_LOCAL=~/input.local ~/recipe.sh
    SHELL
  end
end
