"""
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
