from setuptools import setup

package_name = 'lakerover_mission'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Cikgu Siber',
    maintainer_email='educogator@example.com',
    description='GPS waypoint mission and sampling state machine',
    license='MIT',
    entry_points={
        'console_scripts': [
            'mission_node = lakerover_mission.mission_node:main',
            'gps_node = lakerover_mission.gps_node:main'
        ],
    },
)
