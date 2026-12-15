from setuptools import setup

package_name = 'lakerover_perception'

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
    description='YOLO + StereoNet fusion and benchmark',
    license='MIT',
    entry_points={
        'console_scripts': [
            'perception_node = lakerover_perception.perception_node:main',
            'bench_node = lakerover_perception.bench_node:main'
        ],
    },
)
