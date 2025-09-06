#!/usr/bin/env python3
"""
Reinforcement Learning Dependencies Installer for NIFTY 50 Trading System
Installs PPO and all necessary RL components with proper error handling
"""

import os
import sys
import subprocess
import platform
from pathlib import Path

def print_banner():
    """Print installation banner"""
    print("=" * 80)
    print("🤖 REINFORCEMENT LEARNING SETUP - NIFTY 50 TRADING SYSTEM")
    print("=" * 80)
    print("Installing PPO (Proximal Policy Optimization) and dependencies...")
    print("This will enable RL-enhanced trading strategy optimization")
    print("-" * 80)

def check_python_version():
    """Check if Python version is compatible"""
    print("\n🐍 Checking Python Version...")
    
    version = sys.version_info
    if version.major != 3 or version.minor < 8:
        print(f"❌ Python 3.8+ required. Current: {version.major}.{version.minor}")
        print("💡 Please upgrade Python to 3.8 or higher")
        return False
    
    print(f"✅ Python {version.major}.{version.minor}.{version.micro} (Compatible)")
    return True

def check_system_resources():
    """Check system requirements for RL training"""
    print("\n💻 Checking System Resources...")
    
    try:
        import psutil
        
        # Check RAM
        memory = psutil.virtual_memory()
        memory_gb = memory.total / (1024**3)
        
        if memory_gb < 8:
            print(f"⚠️  Low RAM: {memory_gb:.1f}GB (Recommended: 16GB+ for RL training)")
        else:
            print(f"✅ RAM: {memory_gb:.1f}GB (Sufficient)")
        
        # Check CPU cores
        cpu_count = psutil.cpu_count()
        if cpu_count < 4:
            print(f"⚠️  Few CPU cores: {cpu_count} (Recommended: 8+ for faster training)")
        else:
            print(f"✅ CPU Cores: {cpu_count} (Good)")
            
    except ImportError:
        print("⚠️  Cannot check system resources (psutil not installed)")

def check_gpu_availability():
    """Check for GPU availability for accelerated training"""
    print("\n🎮 Checking GPU Availability...")
    
    try:
        import torch
        if torch.cuda.is_available():
            gpu_count = torch.cuda.device_count()
            gpu_name = torch.cuda.get_device_name(0)
            print(f"✅ CUDA GPU Available: {gpu_name} ({gpu_count} devices)")
            print("🚀 GPU acceleration will be used for RL training")
            return True
        else:
            print("⚠️  No CUDA GPU detected - using CPU for training")
            print("💡 Consider using a GPU for faster RL training")
            return False
    except ImportError:
        print("⚠️  PyTorch not installed yet - GPU check will be done after installation")
        return False

def install_pytorch():
    """Install PyTorch with appropriate CUDA support"""
    print("\n🔥 Installing PyTorch...")
    
    system = platform.system().lower()
    
    # Determine PyTorch installation command based on system and CUDA
    if system == "windows":
        # Windows installation
        torch_cmd = [
            sys.executable, "-m", "pip", "install", 
            "torch", "torchvision", "torchaudio", 
            "--index-url", "https://download.pytorch.org/whl/cu121"
        ]
    else:
        # Linux/macOS installation
        torch_cmd = [
            sys.executable, "-m", "pip", "install", 
            "torch", "torchvision", "torchaudio"
        ]
    
    try:
        print(f"   Running: {' '.join(torch_cmd)}")
        subprocess.run(torch_cmd, check=True)
        print("✅ PyTorch installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ PyTorch installation failed: {e}")
        print("💡 Try manual installation: pip install torch torchvision torchaudio")
        return False

def install_stable_baselines3():
    """Install Stable Baselines3 and related packages with version conflict resolution"""
    print("\n🏗️  Installing Stable Baselines3 (PPO Framework)...")
    
    # Install packages in specific order to avoid conflicts
    installation_steps = [
        {
            "packages": ["gymnasium==0.29.1"],
            "description": "Core Gymnasium environment"
        },
        {
            "packages": ["ale-py==0.8.1"],
            "description": "Arcade Learning Environment (specific version)"
        },
        {
            "packages": ["stable-baselines3==2.2.1"],
            "description": "Core Stable Baselines3"
        },
        {
            "packages": ["sb3-contrib>=2.2.1"],
            "description": "SB3 Contributions"
        },
        {
            "packages": ["tensorboard>=2.14.0"],
            "description": "TensorBoard logging"
        }
    ]
    
    for step in installation_steps:
        print(f"   📦 Installing {step['description']}...")
        for package in step['packages']:
            try:
                print(f"      Installing {package}...")
                subprocess.run([sys.executable, "-m", "pip", "install", package], check=True)
                print(f"      ✅ {package} installed")
            except subprocess.CalledProcessError as e:
                print(f"      ❌ Failed to install {package}: {e}")
                
                # Try alternative installation for ale-py conflict
                if "ale-py" in package:
                    print("      🔄 Trying alternative ale-py installation...")
                    try:
                        subprocess.run([sys.executable, "-m", "pip", "install", "ale-py==0.8.1", "--no-deps"], check=True)
                        print("      ✅ ale-py installed with --no-deps")
                    except subprocess.CalledProcessError:
                        print("      ⚠️  ale-py installation failed, continuing without Atari support")
                        continue
                else:
                    return False
    
    print("✅ Stable Baselines3 suite installed successfully")
    return True

def install_monitoring_tools():
    """Install monitoring and visualization tools"""
    print("\n📊 Installing Monitoring Tools...")
    
    packages = [
        "wandb>=0.16.0",
        "matplotlib>=3.7.0", 
        "seaborn>=0.12.0",
        "plotly>=5.17.0",
        "optuna>=3.4.0"
    ]
    
    for package in packages:
        try:
            print(f"   Installing {package}...")
            subprocess.run([sys.executable, "-m", "pip", "install", package], check=True)
            print(f"   ✅ {package} installed")
        except subprocess.CalledProcessError as e:
            print(f"   ⚠️  Optional package {package} failed: {e}")
    
    print("✅ Monitoring tools installation completed")

def install_rl_utilities():
    """Install additional RL utilities"""
    print("\n🛠️  Installing RL Utilities...")
    
    packages = [
        "rl-zoo3>=2.0.0",
        "huggingface-sb3>=2.2.1", 
        "scipy>=1.11.0",
        "numba>=0.58.0",
        "joblib>=1.3.0"
    ]
    
    for package in packages:
        try:
            print(f"   Installing {package}...")
            subprocess.run([sys.executable, "-m", "pip", "install", package], check=True)
            print(f"   ✅ {package} installed")
        except subprocess.CalledProcessError as e:
            print(f"   ⚠️  Optional package {package} failed: {e}")
    
    print("✅ RL utilities installation completed")

def verify_installation():
    """Verify all RL components are properly installed"""
    print("\n🔍 Verifying Installation...")
    
    tests = [
        ("stable_baselines3", "Stable Baselines3"),
        ("gymnasium", "Gymnasium"),
        ("torch", "PyTorch"),
        ("tensorboard", "TensorBoard"),
        ("numpy", "NumPy"),
        ("matplotlib", "Matplotlib")
    ]
    
    failed_imports = []
    
    for module, name in tests:
        try:
            __import__(module)
            print(f"   ✅ {name} - OK")
        except ImportError as e:
            print(f"   ❌ {name} - FAILED: {e}")
            failed_imports.append(name)
    
    if not failed_imports:
        print("\n🎉 All RL components installed successfully!")
        return True
    else:
        print(f"\n❌ Failed imports: {', '.join(failed_imports)}")
        return False

def test_ppo_creation():
    """Test PPO agent creation"""
    print("\n🧪 Testing PPO Agent Creation...")
    
    try:
        test_code = '''
import gymnasium as gym
from stable_baselines3 import PPO
import numpy as np

# Create a simple test environment
env = gym.make("CartPole-v1")

# Create PPO agent
model = PPO("MlpPolicy", env, verbose=0)

print("✅ PPO agent created successfully")
print(f"   Policy type: {model.policy}")
print(f"   Environment: {env.spec.id}")
print(f"   Action space: {env.action_space}")
print(f"   Observation space: {env.observation_space}")

env.close()
'''
        
        exec(test_code)
        print("✅ PPO test completed successfully")
        return True
        
    except Exception as e:
        print(f"❌ PPO test failed: {e}")
        return False

def create_rl_config():
    """Create RL configuration file"""
    print("\n⚙️  Creating RL Configuration...")
    
    config_dir = Path("app/rl")
    config_dir.mkdir(exist_ok=True)
    
    config_content = '''"""
Reinforcement Learning Configuration for NIFTY 50 Trading System
PPO (Proximal Policy Optimization) settings and hyperparameters
"""

# PPO Hyperparameters
PPO_CONFIG = {
    # Core PPO settings
    "learning_rate": 3e-4,
    "n_steps": 2048,
    "batch_size": 64,
    "n_epochs": 10,
    "gamma": 0.99,
    "gae_lambda": 0.95,
    "clip_range": 0.2,
    "clip_range_vf": None,
    "normalize_advantage": True,
    "ent_coef": 0.0,
    "vf_coef": 0.5,
    "max_grad_norm": 0.5,
    "target_kl": None,
    
    # Network architecture
    "policy_kwargs": {
        "net_arch": [256, 256],
        "activation_fn": "tanh"
    },
    
    # Training settings
    "verbose": 1,
    "tensorboard_log": "./rl_logs/",
    "seed": 42
}

# Environment settings
ENV_CONFIG = {
    "lookback_period": 30,  # Candles to look back
    "max_position_size": 100000,
    "transaction_cost": 0.001,  # 0.1% transaction cost
    "reward_scaling": 1.0,
    "observation_space_size": 50,  # Features in observation space
    "action_space_type": "discrete",  # discrete or continuous
    "max_episode_steps": 1000
}

# Training configuration
TRAINING_CONFIG = {
    "total_timesteps": 100000,
    "eval_freq": 5000,
    "n_eval_episodes": 10,
    "save_freq": 10000,
    "log_interval": 100,
    "checkpoint_dir": "./rl_checkpoints/",
    "model_save_path": "./rl_models/"
}

# Monitoring configuration
MONITORING_CONFIG = {
    "use_wandb": True,
    "wandb_project": "nifty50-rl-trading",
    "wandb_entity": "your-wandb-username",
    "log_metrics": ["episode_reward", "episode_length", "success_rate"],
    "save_replay_buffer": True
}
'''
    
    config_path = config_dir / "config.py"
    with open(config_path, 'w') as f:
        f.write(config_content)
    
    print(f"✅ RL configuration created: {config_path}")

def print_next_steps():
    """Print next steps after installation"""
    print("\n" + "=" * 80)
    print("🎉 REINFORCEMENT LEARNING SETUP COMPLETED!")
    print("=" * 80)
    
    print("\n📋 What was installed:")
    print("   ✅ PyTorch - Deep learning framework")
    print("   ✅ Stable Baselines3 - PPO implementation")
    print("   ✅ Gymnasium - RL environment framework")
    print("   ✅ TensorBoard - Training monitoring")
    print("   ✅ Additional ML/RL utilities")
    
    print("\n🚀 Next Steps:")
    print("   1. 🏗️  Create trading environment:")
    print("      python scripts/create_trading_env.py")
    print()
    print("   2. 🧪 Test PPO training:")
    print("      python scripts/test_rl_training.py")
    print()
    print("   3. 🎯 Integrate with existing strategy:")
    print("      python scripts/integrate_rl_strategy.py")
    print()
    print("   4. 📊 Monitor training:")
    print("      tensorboard --logdir=./rl_logs/")
    print()
    
    print("📖 RL Configuration:")
    print("   • PPO config: app/rl/config.py")
    print("   • Logs: ./rl_logs/")
    print("   • Models: ./rl_models/")
    print("   • Checkpoints: ./rl_checkpoints/")
    
    print("\n⚠️  Important Notes:")
    print("   • RL training requires significant computational resources")
    print("   • Start with small timesteps for initial testing")
    print("   • Use GPU acceleration if available")
    print("   • Monitor overfitting during training")
    
    print("\n🔗 Resources:")
    print("   • Stable Baselines3 docs: https://stable-baselines3.readthedocs.io/")
    print("   • PPO paper: https://arxiv.org/abs/1707.06347")
    print("   • Gymnasium docs: https://gymnasium.farama.org/")
    
    print("\n" + "=" * 80)

def main():
    """Main installation function"""
    try:
        print_banner()
        
        # Pre-installation checks
        if not check_python_version():
            sys.exit(1)
        
        check_system_resources()
        
        # Core installations
        print("\n🔧 Starting RL Component Installation...")
        
        if not install_pytorch():
            print("❌ PyTorch installation failed. Continuing with other components...")
        
        if not install_stable_baselines3():
            print("❌ Critical: Stable Baselines3 installation failed")
            sys.exit(1)
        
        install_monitoring_tools()
        install_rl_utilities()
        
        # Verification
        if not verify_installation():
            print("❌ Installation verification failed")
            sys.exit(1)
        
        check_gpu_availability()
        
        if not test_ppo_creation():
            print("⚠️  PPO test failed, but installation seems complete")
        
        create_rl_config()
        
        print_next_steps()
        
    except KeyboardInterrupt:
        print("\n\n❌ Installation interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Installation failed with error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()