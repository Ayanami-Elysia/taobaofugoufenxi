import os
import subprocess
import logging
from typing import Optional

from config.config import HADOOP_ENABLED, HDFS_NAMENODE, HDFS_USER, HDFS_BASE_PATH

logger = logging.getLogger(__name__)


def upload_to_hdfs(local_path: str, hdfs_relative: str, overwrite: bool = True) -> bool:
    """
    将本地文件上传到 HDFS。
    hdfs_relative: 相对 HDFS_BASE_PATH 的路径，如 'raw/Taobao.csv'
    返回 True 表示上传成功或已绕过（未启用），False 表示失败。
    """
    if not HADOOP_ENABLED:
        logger.info("Hadoop 未启用，跳过上传: %s", local_path)
        return True

    if not os.path.exists(local_path):
        logger.warning("本地文件不存在，无法上传: %s", local_path)
        return False

    hdfs_path = f"{HDFS_NAMENODE}{HDFS_BASE_PATH}/{hdfs_relative}".replace("//", "/").replace(":/", "://")
    hdfs_path = hdfs_path.replace(":///", "://")  # 修正重复斜杠

    cmd = ["hdfs", "dfs", "-put"]
    if overwrite:
        cmd.append("-f")
    cmd.extend([local_path, hdfs_path])

    try:
        logger.info("上传到HDFS: %s -> %s", local_path, hdfs_path)
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return True
    except Exception as e:
        logger.error("上传到HDFS失败，已跳过。cmd=%s, error=%s", " ".join(cmd), e)
        return False

