"""Launch the LakeRover application nodes (NOT the TROS camera/AI stack; see scripts/run_perception_stack.sh).

    ros2 launch lakerover_bringup lakerover.launch.py
    ros2 launch lakerover_bringup lakerover.launch.py use_mission:=true waypoints_file:=/path/waypoints.json
    ros2 launch lakerover_bringup lakerover.launch.py pico_port:=/dev/pts/4   # with tools/fake_pico.py
Stop: Ctrl-C (the bridge sends a zero command on exit; the Pico also stops on heartbeat loss).
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = get_package_share_directory('lakerover_bringup')
    params = os.path.join(share, 'config', 'lakerover.yaml')
    return LaunchDescription([
        DeclareLaunchArgument('pico_port', default_value='/dev/ttyS1'),
        DeclareLaunchArgument('gps_port', default_value='/dev/ttyUSB0'),
        DeclareLaunchArgument('use_mission', default_value='false'),
        DeclareLaunchArgument('waypoints_file', default_value=os.path.join(share, 'config', 'waypoints.json')),
        Node(package='lakerover_bridge', executable='bridge_node', name='lakerover_bridge',
             parameters=[params, {'port': LaunchConfiguration('pico_port')}], output='screen'),
        Node(package='lakerover_mission', executable='gps_node', name='lakerover_gps',
             parameters=[params, {'port': LaunchConfiguration('gps_port')}], output='screen'),
        Node(package='lakerover_perception', executable='perception_node', name='lakerover_perception',
             parameters=[params], output='screen'),
        Node(package='lakerover_mission', executable='mission_node', name='lakerover_mission',
             parameters=[params, {'waypoints_file': LaunchConfiguration('waypoints_file')}],
             condition=IfCondition(LaunchConfiguration('use_mission')), output='screen'),
    ])
