"""Own short-lived GPU telemetry helpers; retain unconfirmed cleanup on one loop."""

import asyncio


GPU_QUERY_TIMEOUT_SECONDS = 5
GPU_QUERY_CLEANUP_SECONDS = 5
_pending = set()


class GpuQueryCleanupError(RuntimeError):
    def __init__(self):
        super().__init__('GPU telemetry helper cleanup is unconfirmed; retry retained cleanup before new queries.')


async def _capture(awaitable):
    # Keep late failures as data when a shielded caller is cancelled.
    try:
        return await awaitable, None
    except (Exception, asyncio.CancelledError) as error:
        return None, error


class _OwnedQuery:
    def __init__(self):
        self.loop = asyncio.get_running_loop()
        self.spawn = None
        self.process = None
        self.communication = None
        self.wait = None
        self.cleaning = False

    async def adopt(self):
        if self.spawn is not None:
            process, error = await asyncio.shield(self.spawn)
            self.spawn = None
            self.process = process
            if error is not None:
                raise error

    def drain(self):
        if self.communication is None:
            self.communication = asyncio.create_task(_capture(self.process.communicate()))

    async def run(self, command):
        async with asyncio.timeout(GPU_QUERY_TIMEOUT_SECONDS):
            self.spawn = asyncio.create_task(_capture(asyncio.create_subprocess_exec(
                *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)))
            await self.adopt()
            self.drain()
            result, error = await asyncio.shield(self.communication)
            if error is not None:
                raise error
            if self.process.returncode != 0:
                raise ValueError('NVIDIA telemetry failed. Check device visibility and UUID.')
            return result[0]

    async def cleanup(self):
        if asyncio.get_running_loop() is not self.loop or self.cleaning:
            raise GpuQueryCleanupError()
        self.cleaning = True
        try:
            async with asyncio.timeout(GPU_QUERY_CLEANUP_SECONDS):
                try:
                    await self.adopt()
                except (Exception, asyncio.CancelledError):
                    if self.spawn is not None:
                        raise  # Pending adoption/cancellation retains ownership.
                    # A completed factory failure supplied no process handle.
                    # The factory/subprocess library is responsible for failed creation.
                if self.process is None:
                    return
                self.drain()
                if self.process.returncode is None:
                    try:
                        self.process.kill()
                    except ProcessLookupError:
                        pass  # Disappearance is not exit/reaping confirmation.
                if self.wait is None:
                    self.wait = asyncio.create_task(_capture(self.process.wait()))
                _, error = await asyncio.shield(self.wait)
                if error is not None:
                    self.wait = None  # A later explicit retry can attempt confirmation again.
                    raise GpuQueryCleanupError()
                await asyncio.shield(self.communication)  # Consume captured pipe errors too.
                self.process = None
                self.communication = None
                self.wait = None
        finally:
            self.cleaning = False


def pending_query_count():
    return len(_pending)


async def retry_pending_cleanup():
    """Retry only retained handles/tasks on their original live event loop."""
    for owner in tuple(_pending):
        try:
            await owner.cleanup()
        except asyncio.CancelledError:
            raise
        except Exception:
            raise GpuQueryCleanupError() from None
        _pending.discard(owner)


async def query_output(command):
    if _pending:
        raise GpuQueryCleanupError()
    owner, primary = _OwnedQuery(), None
    try:
        try:
            return await owner.run(command)
        except TimeoutError:
            raise ValueError('NVIDIA telemetry query timed out.') from None
        except OSError:
            raise ValueError('NVIDIA telemetry process/query failed.') from None
    except (Exception, asyncio.CancelledError) as error:
        primary = error
        raise
    finally:
        try:
            await owner.cleanup()
        except (Exception, asyncio.CancelledError) as error:
            _pending.add(owner)
            if isinstance(error, asyncio.CancelledError):
                raise
            if isinstance(primary, asyncio.CancelledError):
                raise primary from None
            raise GpuQueryCleanupError() from None
