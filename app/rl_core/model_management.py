"""
Model Registry and Training Manager for RL System
"""

import os
import asyncio
import json
import shutil
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import uuid

from app.core.logging import get_logger
from app.core.config import settings
from app.database.operations import db_service

from .interfaces import IModelRegistry, ITrainingManager
from .base_types import ModelMetadata, TrainingConfig
from .ppo_agent import PPOTradingAgent

logger = get_logger(__name__)


class ModelRegistry(IModelRegistry):
    """Manages RL model lifecycle including registration, versioning, and deployment."""
    
    def __init__(self):
        self.model_storage_path = Path(settings.rl.model_storage_path_full)
        self.model_storage_path.mkdir(parents=True, exist_ok=True)
        self._model_cache: Dict[str, Any] = {}
    
    async def register_model(self, model_path: str, metadata: ModelMetadata) -> str:
        """Register a new trained model with metadata."""
        try:
            if not metadata.version:
                metadata.version = self._generate_version()
            
            version_dir = self.model_storage_path / metadata.version
            version_dir.mkdir(parents=True, exist_ok=True)
            
            # Copy model file
            dest_model_path = version_dir / "model"
            shutil.copy2(model_path + ".zip", str(dest_model_path) + ".zip")
            
            # Save metadata
            metadata_path = version_dir / "metadata.json"
            with open(metadata_path, 'w') as f:
                json.dump(metadata.to_dict(), f, indent=2)
            
            # Store in database
            await self._store_model_in_database(metadata, str(dest_model_path))
            
            logger.info(f"Model registered: {metadata.version}")
            return metadata.version
        except Exception as e:
            logger.error(f"Failed to register model: {e}")
            raise
    
    async def load_model(self, version: str) -> Any:
        """Load a specific model version."""
        try:
            if version in self._model_cache:
                return self._model_cache[version]
            
            model_path = self.model_storage_path / version / "model"
            if not os.path.exists(str(model_path) + ".zip"):
                raise FileNotFoundError(f"Model not found: {model_path}")
            
            from stable_baselines3 import PPO
            model = PPO.load(str(model_path))
            self._model_cache[version] = model
            
            return model
        except Exception as e:
            logger.error(f"Failed to load model {version}: {e}")
            raise
    
    async def get_active_model(self) -> Tuple[str, Any]:
        """Get currently active model."""
        active_version = await self._get_active_model_version()
        if not active_version:
            raise ValueError("No active model found")
        model = await self.load_model(active_version)
        return active_version, model
    
    async def set_active_model(self, version: str) -> bool:
        """Set model as active."""
        try:
            await db_service.execute_query("UPDATE rl_models SET is_active = FALSE")
            await db_service.execute_query(
                "UPDATE rl_models SET is_active = TRUE WHERE version = %s", (version,)
            )
            self._model_cache.clear()
            return True
        except Exception as e:
            logger.error(f"Failed to activate model {version}: {e}")
            return False
    
    async def list_models(self) -> List[ModelMetadata]:
        """List all registered models."""
        try:
            models = await db_service.execute_query(
                "SELECT * FROM rl_models ORDER BY created_at DESC"
            )
            return [self._row_to_metadata(row) for row in models]
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            return []
    
    def _generate_version(self) -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"v{timestamp}_{str(uuid.uuid4())[:8]}"
    
    async def _store_model_in_database(self, metadata: ModelMetadata, model_path: str):
        await db_service.execute_query(
            """INSERT INTO rl_models (version, model_path, created_at, 
               performance_metrics, is_active, training_config, model_type, description)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (metadata.version, model_path, metadata.created_at,
             json.dumps(metadata.performance_metrics), metadata.is_active,
             json.dumps({}), metadata.model_type, metadata.description)
        )
    
    async def _get_active_model_version(self) -> Optional[str]:
        result = await db_service.execute_query(
            "SELECT version FROM rl_models WHERE is_active = TRUE LIMIT 1"
        )
        return result[0]['version'] if result else None
    
    def _row_to_metadata(self, row) -> ModelMetadata:
        return ModelMetadata(
            version=row['version'],
            model_type=row['model_type'] or 'PPO',
            created_at=row['created_at'],
            performance_metrics=row['performance_metrics'] or {},
            is_active=row['is_active'] or False,
            description=row['description'] or ''
        )


class TrainingManager(ITrainingManager):
    """Manages RL training sessions."""
    
    def __init__(self):
        self.model_registry = ModelRegistry()
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
    
    async def start_training(self, config: TrainingConfig, environment, symbol: str = "RELIANCE") -> str:
        """Start new training session."""
        session_id = self._generate_session_id()
        
        ppo_agent = PPOTradingAgent(symbol=symbol, training_config=config)
        
        session_info = {
            'session_id': session_id,
            'symbol': symbol,
            'config': config,
            'start_time': datetime.now(),
            'status': 'running',
            'agent': ppo_agent
        }
        
        self.active_sessions[session_id] = session_info
        await self._store_training_session(session_info)
        
        # Start training asynchronously
        asyncio.create_task(self._run_training_session(session_id))
        
        return session_id
    
    async def stop_training(self, session_id: str) -> bool:
        """Stop training session."""
        if session_id in self.active_sessions:
            self.active_sessions[session_id]['status'] = 'stopped'
            return True
        return False
    
    async def get_training_progress(self, session_id: str) -> Dict[str, Any]:
        """Get training progress."""
        if session_id in self.active_sessions:
            return self.active_sessions[session_id]
        return {'error': 'Session not found'}
    
    async def evaluate_model(self, model_version: str, evaluation_steps: int = 1000) -> Dict[str, float]:
        """Evaluate model performance."""
        return {'mean_reward': 0.0, 'evaluation_steps': evaluation_steps}
    
    async def _run_training_session(self, session_id: str):
        """Run training process."""
        try:
            session_info = self.active_sessions[session_id]
            # Training logic would go here
            session_info['status'] = 'completed'
        except Exception as e:
            logger.error(f"Training failed: {e}")
    
    def _generate_session_id(self) -> str:
        return f"train_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{str(uuid.uuid4())[:8]}"
    
    async def _store_training_session(self, session_info: Dict[str, Any]):
        """Store session in database."""
        pass


# Global instances
model_registry = ModelRegistry()
training_manager = TrainingManager()