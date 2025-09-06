#!/usr/bin/env python3
"""
RL Database Schema Initialization Script

This script initializes the RL database schema for the NIFTY 50 trading system.
It creates the necessary tables, views, indexes, and functions for RL operations.
"""

import asyncio
import argparse
import sys
from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def get_async_engine():
    """Get async database engine"""
    return create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30
    )


class RLDatabaseInitializer:
    """Initialize RL database schema"""
    
    def __init__(self, force: bool = False, validate_only: bool = False):
        self.force = force
        self.validate_only = validate_only
        self.engine = None
        
    async def initialize(self):
        """Main initialization method"""
        try:
            logger.info("Starting RL database initialization")
            
            # Create engine
            self.engine = get_async_engine()
            
            # Validate connection
            await self._validate_connection()
            
            if self.validate_only:
                await self._validate_existing_schema()
            else:
                # Get existing tables
                existing_tables = await self._get_existing_tables()
                rl_tables = await self._get_rl_tables()
                
                # Create or update schema
                await self._create_rl_schema(existing_tables, rl_tables)
                
                # Validate final schema
                await self._validate_final_schema()
            
            logger.info("RL database initialization completed successfully")
            
        except Exception as e:
            logger.error("RL database initialization failed", error=str(e))
            raise
        finally:
            if self.engine:
                await self.engine.dispose()
    
    async def _validate_connection(self):
        """Validate database connection"""
        try:
            async with self.engine.begin() as conn:
                result = await conn.execute(text("SELECT 1"))
                row = result.fetchone()
            logger.info("Database connection validated successfully")
        except Exception as e:
            logger.error("Database connection validation failed", error=str(e))
            raise
    
    async def _get_existing_tables(self) -> list:
        """Get list of existing tables"""
        try:
            async with self.engine.begin() as conn:
                result = await conn.execute(text("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public'
                """))
                rows = result.fetchall()
                rows = result.fetchall()
                tables = [row[0] for row in rows]
                return tables
        except Exception as e:
            logger.error("Failed to get existing tables", error=str(e))
            raise
    
    async def _get_rl_tables(self) -> list:
        """Get list of RL table names"""
        return [
            'rl_models',
            'rl_training_sessions',
            'simple_rl_observations',
            'simple_rl_decisions',
            'feature_store',
            'rl_performance_metrics',
            'schema_version'
        ]
    
    async def _validate_existing_schema(self):
        """Validate existing RL schema"""
        logger.info("Validating existing RL schema")
        
        rl_tables = await self._get_rl_tables()
        validation_results = {}
        
        async with self.engine.begin() as conn:
            for table in rl_tables:
                try:
                    # Check if table exists
                    result = await conn.execute(text(f"""
                        SELECT COUNT(*) FROM information_schema.tables 
                        WHERE table_name = '{table}' AND table_schema = 'public'
                    """))
                    exists = (result.fetchone())[0] > 0
                    
                    if exists:
                        # Validate table structure
                        result = await conn.execute(text(f"""
                            SELECT column_name, data_type 
                            FROM information_schema.columns 
                            WHERE table_name = '{table}' AND table_schema = 'public'
                            ORDER BY ordinal_position
                        """))
                        columns = result.fetchall()
                        validation_results[table] = {
                            'exists': True,
                            'columns': len(columns),
                            'column_details': columns
                        }
                    else:
                        validation_results[table] = {'exists': False}
                        
                except Exception as e:
                    validation_results[table] = {'exists': False, 'error': str(e)}
        
        # Report validation results
        for table, result in validation_results.items():
            if result['exists']:
                logger.info(f"✓ Table '{table}' exists with {result['columns']} columns")
            else:
                logger.warning(f"✗ Table '{table}' does not exist")
                if 'error' in result:
                    logger.error(f"  Error: {result['error']}")
        
        # Summary
        existing_count = sum(1 for r in validation_results.values() if r['exists'])
        total_count = len(validation_results)
        logger.info(f"Schema validation complete: {existing_count}/{total_count} RL tables exist")
    
    async def _create_rl_schema(self, existing_tables: list, rl_tables: list):
        """Create or update RL schema"""
        logger.info("Creating/updating RL database schema")
        
        # Check which RL tables already exist
        existing_rl_tables = [table for table in rl_tables if table in existing_tables]
        missing_rl_tables = [table for table in rl_tables if table not in existing_tables]
        
        if existing_rl_tables and not self.force:
            logger.info(f"Found existing RL tables: {existing_rl_tables}")
            logger.info("Use --force flag to recreate existing tables")
            
            if missing_rl_tables:
                logger.info(f"Creating missing RL tables: {missing_rl_tables}")
                await self._execute_rl_schema()
        else:
            if self.force and existing_rl_tables:
                logger.warning(f"Force mode: dropping existing RL tables: {existing_rl_tables}")
                await self._drop_rl_tables(existing_rl_tables)
            
            # Read and execute the complete schema
            await self._execute_rl_schema()
    
    async def _drop_rl_tables(self, tables_to_drop: list):
        """Drop existing RL tables"""
        logger.warning(f"Dropping RL tables: {tables_to_drop}")
        
        async with self.engine.begin() as conn:
            for table in tables_to_drop:
                try:
                    await conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE"))
                    logger.info(f"Dropped table: {table}")
                except Exception as e:
                    logger.error(f"Failed to drop table {table}", error=str(e))
                    # Continue with other tables
    
    async def _execute_rl_schema(self):
        """Execute the complete RL schema"""
        logger.info("Executing complete RL schema")
        
        schema_file = project_root / "app" / "database" / "schema.sql"
        
        if not schema_file.exists():
            raise FileNotFoundError(f"Schema file not found: {schema_file}")
        
        schema_content = schema_file.read_text()
        
        # Split the schema into individual statements
        statements = self._split_sql_statements(schema_content)
        
        async with self.engine.begin() as conn:
            try:
                for i, statement in enumerate(statements):
                    if statement.strip():  # Skip empty statements
                        try:
                            await conn.execute(text(statement))
                            logger.debug(f"Executed statement {i+1}/{len(statements)}")
                        except Exception as e:
                            logger.warning(f"Statement {i+1} failed (may be expected): {e}")
                            # Continue with other statements as some may fail due to existing objects
                
                logger.info("RL schema executed successfully")
            except Exception as e:
                logger.error("Failed to execute RL schema", error=str(e))
                raise
    
    def _split_sql_statements(self, schema_content: str) -> list:
        """Split SQL content into individual statements while preserving function definitions"""
        # More sophisticated SQL parsing that handles PostgreSQL functions
        statements = []
        current_statement = ""
        in_function = False
        dollar_quote_tag = None
        lines = schema_content.split('\n')
        
        for line in lines:
            # Skip comment-only lines
            if line.strip().startswith('--'):
                continue
                
            # Remove inline comments
            if '--' in line and not in_function:
                line = line[:line.index('--')]
            
            # Check for dollar quoting (PostgreSQL function bodies)
            if '$' in line and not in_function:
                # Look for dollar quote start
                dollar_matches = []
                i = 0
                while i < len(line):
                    if line[i] == '$':
                        # Find the closing $
                        end = line.find('$', i + 1)
                        if end != -1:
                            tag = line[i:end+1]
                            dollar_matches.append((i, tag))
                            i = end + 1
                        else:
                            i += 1
                    else:
                        i += 1
                
                if dollar_matches:
                    dollar_quote_tag = dollar_matches[0][1]
                    in_function = True
            
            current_statement += line + '\n'
            
            # Check for end of dollar quoting
            if in_function and dollar_quote_tag and dollar_quote_tag in line:
                # Count occurrences to ensure we match the closing tag
                if line.count(dollar_quote_tag) >= 2 or (current_statement.count(dollar_quote_tag) >= 2):
                    in_function = False
                    dollar_quote_tag = None
            
            # Check for statement end (semicolon) when not in function
            if not in_function and line.strip().endswith(';'):
                statements.append(current_statement.strip())
                current_statement = ""
        
        # Add any remaining statement
        if current_statement.strip():
            statements.append(current_statement.strip())
        
        # Filter out empty statements
        return [stmt for stmt in statements if stmt and not stmt.isspace()]
    
    async def _validate_final_schema(self):
        """Validate the final schema after creation"""
        logger.info("Validating final RL schema")
        
        rl_tables = await self._get_rl_tables()
        
        async with self.engine.begin() as conn:
            validation_success = True
            
            for table in rl_tables:
                try:
                    # Check table exists
                    result = await conn.execute(text(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_name = '{table}' AND table_schema = 'public'"))
                    exists = (result.fetchone())[0] > 0
                    
                    if exists:
                        # Test basic operations
                        await conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
                        logger.info(f"✓ Table '{table}' is accessible")
                    else:
                        logger.error(f"✗ Table '{table}' was not created")
                        validation_success = False
                        
                except Exception as e:
                    logger.error(f"✗ Table '{table}' validation failed", error=str(e))
                    validation_success = False
            
            # Test views
            views_to_test = ['rl_model_performance_view', 'recent_rl_decisions_view']
            for view in views_to_test:
                try:
                    await conn.execute(text(f"SELECT COUNT(*) FROM {view}"))
                    logger.info(f"✓ View '{view}' is accessible")
                except Exception as e:
                    logger.error(f"✗ View '{view}' validation failed", error=str(e))
                    validation_success = False
        
        if validation_success:
            logger.info("✓ Final schema validation completed successfully")
        else:
            logger.error("✗ Final schema validation failed")
            raise RuntimeError("Schema validation failed")
    
    async def get_schema_info(self) -> dict:
        """Get information about the current schema"""
        try:
            async with self.engine.begin() as conn:
                # Get table information
                result = await conn.execute(text("""
                    SELECT 
                        t.table_name,
                        COUNT(c.column_name) as column_count
                    FROM information_schema.tables t
                    LEFT JOIN information_schema.columns c ON t.table_name = c.table_name
                    WHERE t.table_schema = 'public'
                    AND t.table_name LIKE '%rl_%'
                    GROUP BY t.table_name
                    ORDER BY t.table_name
                """))
                tables = {row[0]: row[1] for row in result.fetchall()}
                
                # Get view information
                result = await conn.execute(text("""
                    SELECT table_name 
                    FROM information_schema.views 
                    WHERE table_schema = 'public'
                    AND table_name LIKE '%rl_%'
                """))
                views = [row[0] for row in result.fetchall()]
                
                return {
                    'tables': tables,
                    'views': views,
                    'total_tables': len(tables),
                    'total_views': len(views)
                }
        except Exception as e:
            logger.error("Failed to get schema info", error=str(e))
            return {'error': str(e)}


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Initialize RL database schema",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/init_rl_db.py                    # Create missing RL tables
  python scripts/init_rl_db.py --force            # Recreate all RL tables
  python scripts/init_rl_db.py --validate-only    # Only validate existing schema
        """
    )
    
    parser.add_argument(
        '--force', 
        action='store_true',
        help='Force recreation of existing RL tables (destructive operation)'
    )
    
    parser.add_argument(
        '--validate-only',
        action='store_true', 
        help='Only validate schema without making changes'
    )
    
    parser.add_argument(
        '--info',
        action='store_true',
        help='Show current RL schema information and exit'
    )
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.force and args.validate_only:
        print("Error: --force and --validate-only cannot be used together")
        sys.exit(1)
    
    try:
        initializer = RLDatabaseInitializer(
            force=args.force,
            validate_only=args.validate_only
        )
        
        if args.info:
            # Just show schema info
            initializer.engine = get_async_engine()
            schema_info = await initializer.get_schema_info()
            
            if 'error' in schema_info:
                print(f"Error getting schema info: {schema_info['error']}")
                sys.exit(1)
            
            print("\nRL Database Schema Information:")
            print(f"  Tables: {schema_info['total_tables']}")
            for table, columns in schema_info['tables'].items():
                print(f"    {table} ({columns} columns)")
            
            print(f"  Views: {schema_info['total_views']}")
            for view in schema_info['views']:
                print(f"    {view}")
            
            await initializer.engine.dispose()
        else:
            # Run initialization
            await initializer.initialize()
            print("\n✓ RL database initialization completed successfully!")
    
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())