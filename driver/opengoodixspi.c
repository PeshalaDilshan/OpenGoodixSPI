// SPDX-License-Identifier: GPL-2.0-only
/*
 * OpenGoodixSPI - profile-aware Goodix SPI transport driver.
 *
 * The kernel module owns the SPI transport, ACPI reset GPIO and IRQ path.
 * Protocol state, TLS and biometric matching belong in the user-space
 * libfprint backend.  Never flash firmware as a side effect of probe.
 */

#include <linux/acpi.h>
#include <linux/cdev.h>
#include <linux/compat.h>
#include <linux/debugfs.h>
#include <linux/delay.h>
#include <linux/device.h>
#include <linux/fs.h>
#include <linux/gpio/consumer.h>
#include <linux/interrupt.h>
#include <linux/kfifo.h>
#include <linux/kref.h>
#include <linux/list.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/poll.h>
#include <linux/slab.h>
#include <linux/spi/spi.h>
#include <linux/uaccess.h>
#include <linux/version.h>
#include <linux/wait.h>
#include <linux/unaligned.h>

#include "opengoodix.h"

#define DRIVER_NAME            "opengoodixspi"
#define DRIVER_CLASS           "opengoodix"
#define DRIVER_VERSION         "0.3.1"
#define DRIVER_RELEASE_ID      "OGS-0.3.1"
#define DRIVER_SERIAL_NUMBER   "OGS-000001"
#ifndef OPENGOODIX_BUILD_ID
#define OPENGOODIX_BUILD_ID    "source-archive"
#endif
#define SPI_MAX_COMMAND_SIZE   32768U
#define SPI_MAX_FRAME_SIZE     32768U
#define SPI_READ_CHUNK_SIZE    4096U
#define LOG_FIFO_SIZE          4096U
#define RX_QUEUE_DEPTH         16U
#define RX_QUEUE_RESUME_DEPTH  8U
#define RX_DRAIN_MAX_FRAMES    RX_QUEUE_DEPTH
#define GOODIX_OUTER_WRITE     0xA0
#define GOODIX_OUTER_READ      0xB0
#define GOODIX_NULL_CHECKSUM   0x88
#define GOODIX_CHECKSUM_SEED   0xAA

static struct class *opengoodix_class;

static bool debug_enabled;
module_param(debug_enabled, bool, 0644);
static bool enable_profile_only;
module_param(enable_profile_only, bool, 0644);
MODULE_PARM_DESC(enable_profile_only,
		 "Allow binding devices with known but not yet validated passive profiles (default: false)");
MODULE_PARM_DESC(debug_enabled,
		 "Log the first 32 bytes of each SPI frame to debugfs (default: false)");

enum opengoodix_state {
	STATE_OFFLINE = OPENGOODIX_STATE_OFFLINE,
	STATE_PROFILE_ONLY = OPENGOODIX_STATE_PROFILE_ONLY,
	STATE_TRANSPORT_READY = OPENGOODIX_STATE_TRANSPORT_READY,
	STATE_ERROR = OPENGOODIX_STATE_ERROR,
};

struct opengoodix_profile {
	const char *name;
	const char *acpi_id;
	u32 profile_id;
	bool transport_enabled;
	bool configure_spi;
	bool cs_high;
	u32 max_speed_hz;
	int reset_crs_index;
	bool reset_active_high;
	u32 reset_assert_ms;
	u32 reset_settle_ms;
};

/*
 * The GXFP51A0 profile is based on hardware-verified bring-up:
 *   - SPI mode 0 with SPI_CS_HIGH, initially qualified at 1 MHz;
 *   - ACPI _CRS GpioInt at index 0 and reset GpioIo at index 1;
 *   - GPIO reset is active high: assert HIGH for 10 ms, release LOW,
 *     then allow 100 ms for the MCU to boot.
 * Other ACPI IDs remain profile-only until their electrical and protocol
 * differences have their own verified profiles.
 */
static const struct opengoodix_profile profile_gxfp51a0 = {
	.name = "GXFP51A0 / GF3658 ST411",
	.acpi_id = "GXFP51A0",
	.profile_id = 0x5100,
	.transport_enabled = true,
	.configure_spi = true,
	.cs_high = true,
	.max_speed_hz = 1000000,
	.reset_crs_index = 1,
	.reset_active_high = true,
	.reset_assert_ms = 10,
	.reset_settle_ms = 100,
};

/* Passive profiles are deliberately opt-in until their electrical and
 * protocol characteristics have been verified on the target hardware. */
static const struct opengoodix_profile profile_gxfp5187 = {
	.name = "GXFP5187 (unqualified)",
	.acpi_id = "GXFP5187",
	.profile_id = 0x5187,
	.transport_enabled = false,
	.configure_spi = false,
	.cs_high = false,
	.max_speed_hz = 0,
	.reset_crs_index = -1,
};

static const struct opengoodix_profile profile_gxfp3287 = {
	.name = "GXFP3287 (unqualified)",
	.acpi_id = "GXFP3287",
	.profile_id = 0x3287,
	.transport_enabled = false,
	.configure_spi = false,
	.cs_high = false,
	.max_speed_hz = 0,
	.reset_crs_index = -1,
};

struct opengoodix_frame {
	struct list_head node;
	size_t len;
	size_t offset;
	u8 bytes[];
};

struct opengoodix_data {
	struct kref refcount;
	struct spi_device *spi;
	struct device *dev;
	const struct opengoodix_profile *profile;
	struct gpio_desc *reset_gpio;

	struct cdev cdev;
	struct device *char_device;
	char instance_name[64];
	dev_t devt;
	bool chrdev_region_allocated;
	bool cdev_added;

	/* io_lock serializes all physical SPI transactions. */
	struct mutex io_lock;
	/* read_lock protects the bounded response-frame queue and user read offsets. */
	struct mutex read_lock;
	wait_queue_head_t read_wq;
	struct list_head rx_frames;
	atomic_t queued_frames;
	atomic_t irq_backpressure;
	bool irq_requested;
	bool dead;

	struct dentry *debugfs_dir;
	struct kfifo log_fifo;
	spinlock_t log_lock;
	bool log_fifo_allocated;

	u8 *tx_buf;
	u8 *rx_buf;
	enum opengoodix_state state;
};

static void opengoodix_data_release(struct kref *ref)
{
	struct opengoodix_data *data =
		container_of(ref, struct opengoodix_data, refcount);

	struct opengoodix_frame *frame, *next;

	list_for_each_entry_safe(frame, next, &data->rx_frames, node) {
		list_del(&frame->node);
		kfree(frame);
	}
	if (data->log_fifo_allocated)
		kfifo_free(&data->log_fifo);
	kfree(data->tx_buf);
	kfree(data->rx_buf);
	put_device(data->dev);
	kfree(data);
}

static void opengoodix_log_packet(struct opengoodix_data *data,
				  const char *tag,
				  const u8 *buf, size_t len)
{
	char msg[128];
	int msg_len;

	if (!debug_enabled || !data->log_fifo_allocated)
		return;

	msg_len = scnprintf(msg, sizeof(msg), "%s: %*ph\n", tag,
			    (int)min_t(size_t, len, 32), buf);
	if (msg_len > 0)
		kfifo_in_spinlocked(&data->log_fifo, msg, msg_len,
				    &data->log_lock);
}

static int opengoodix_debugfs_open(struct inode *inode, struct file *file)
{
	struct opengoodix_data *data = inode->i_private;

	if (!kref_get_unless_zero(&data->refcount))
		return -ENODEV;
	file->private_data = data;
	return 0;
}

static int opengoodix_debugfs_release(struct inode *inode, struct file *file)
{
	struct opengoodix_data *data = file->private_data;

	kref_put(&data->refcount, opengoodix_data_release);
	return 0;
}

static ssize_t opengoodix_debugfs_read(struct file *file, char __user *user_buf,
				       size_t count, loff_t *ppos)
{
	struct opengoodix_data *data = file->private_data;
	char *bounce_buf;
	unsigned int copied;

	if (count == 0)
		return 0;
	if (READ_ONCE(data->dead))
		return -ENODEV;

	count = min_t(size_t, count, LOG_FIFO_SIZE);
	bounce_buf = kmalloc(count, GFP_KERNEL);
	if (!bounce_buf)
		return -ENOMEM;

	copied = kfifo_out_spinlocked(&data->log_fifo, bounce_buf, count,
				      &data->log_lock);
	if (copied && copy_to_user(user_buf, bounce_buf, copied)) {
		kfree(bounce_buf);
		return -EFAULT;
	}

	kfree(bounce_buf);
	return copied;
}

static const struct file_operations opengoodix_debugfs_fops = {
	.owner = THIS_MODULE,
	.open = opengoodix_debugfs_open,
	.release = opengoodix_debugfs_release,
	.read = opengoodix_debugfs_read,
	.llseek = noop_llseek,
};

static u8 opengoodix_checksum(const u8 *buf, size_t len)
{
	u8 sum = 0;
	size_t i;

	for (i = 0; i < len; i++)
		sum += buf[i];
	return (u8)(GOODIX_CHECKSUM_SEED - sum);
}

/* Commands with the no-ACK low bit set use checksum-plus-one. */
static u8 opengoodix_command_checksum(const u8 *buf, size_t len)
{
	u8 checksum = opengoodix_checksum(buf, len);

	if (len && (buf[0] & 0x01))
		checksum++;
	return checksum;
}

static int opengoodix_validate_command(const u8 *buf, size_t len)
{
	u16 inner_len;

	if (!buf || len < 4 || len > SPI_MAX_COMMAND_SIZE)
		return -EINVAL;

	/* Keep firmware-update and production/provisioning groups out of the
	 * generic transport ABI. Those operations can alter firmware or keys. */
	if ((buf[0] >> 4) == 0x0e || (buf[0] >> 4) == 0x0f)
		return -EPERM;

	inner_len = get_unaligned_le16(buf + 1);
	if ((size_t)inner_len + 3 != len)
		return -EMSGSIZE;

	if (buf[len - 1] == GOODIX_NULL_CHECKSUM)
		return 0;

	if (buf[len - 1] != opengoodix_command_checksum(buf, len - 1))
		return -EBADMSG;

	return 0;
}

static int opengoodix_spi_read_exact(struct opengoodix_data *data,
				     u8 *dst, size_t len)
{
	size_t offset = 0;
	size_t controller_limit = spi_max_transfer_size(data->spi);

	if (!controller_limit)
		return -EIO;

	while (offset < len) {
		struct spi_transfer transfer = { 0 };
		size_t chunk = min_t(size_t, len - offset,
				     min_t(size_t, controller_limit,
					   SPI_READ_CHUNK_SIZE));
		int ret;

		transfer.rx_buf = dst + offset;
		transfer.len = chunk;
		transfer.bits_per_word = 8;
		ret = spi_sync_transfer(data->spi, &transfer, 1);
		if (ret)
			return ret;
		offset += chunk;
	}

	return 0;
}

static int opengoodix_spi_write_command(struct opengoodix_data *data,
					const u8 *command, size_t len)
{
	u8 header[4];
	int ret;

	if (len > U16_MAX)
		return -EMSGSIZE;

	header[0] = GOODIX_OUTER_WRITE;
	header[1] = len & 0xff;
	header[2] = (len >> 8) & 0xff;
	header[3] = (u8)(header[0] + header[1] + header[2]);

	/*
	 * GXFP51A0's Windows transport writes the four-byte outer header and
	 * inner command as separate SPI messages, with an approximately 2 ms
	 * gap (and therefore separate chip-select assertions).
	 */
	opengoodix_log_packet(data, "TX-HDR", header, sizeof(header));
	ret = spi_write(data->spi, header, sizeof(header));
	if (ret)
		return ret;

	usleep_range(2000, 2500);
	opengoodix_log_packet(data, "TX-BODY", command, len);
	ret = spi_write(data->spi, command, len);
	return ret;
}

static int opengoodix_spi_read_frame(struct opengoodix_data *data)
{
	u8 header[4];
	u8 type;
	u16 body_len;
	u8 *body;
	int ret;

	ret = opengoodix_spi_read_exact(data, header, sizeof(header));
	if (ret)
		return ret;

	if (header[0] == 0xff && header[1] == 0xff &&
	    header[2] == 0xff && header[3] == 0xff)
		return -ENODATA;
	if (header[0] == 0x00 && header[1] == 0x00 &&
	    header[2] == 0x00 && header[3] == 0x00)
		return -ENODATA;

	type = header[0] & 0xf0;
	if (type != GOODIX_OUTER_WRITE && type != GOODIX_OUTER_READ)
		return -EPROTO;
	if ((u8)(header[0] + header[1] + header[2]) != header[3])
		return -EBADMSG;

	body_len = get_unaligned_le16(header + 1);
	if (!body_len || body_len > SPI_MAX_FRAME_SIZE - sizeof(header))
		return -EMSGSIZE;

	body = data->rx_buf + sizeof(header);
	ret = opengoodix_spi_read_exact(data, body, body_len);
	if (ret)
		return ret;

	/* Plain Goodix messages have an inner command envelope. TLS frames do not. */
	if (type == GOODIX_OUTER_WRITE) {
		u16 inner_len;

		if (body_len < 4)
			return -EBADMSG;
		inner_len = get_unaligned_le16(body + 1);
		if ((size_t)inner_len + 3 != body_len)
			return -EBADMSG;
		if (body[body_len - 1] != GOODIX_NULL_CHECKSUM &&
		    body[body_len - 1] !=
		    opengoodix_command_checksum(body, body_len - 1))
			return -EBADMSG;
	}

	memcpy(data->rx_buf, header, sizeof(header));
	/*
	 * GXFP51A0 OTP replies contain the device's factory serial in cleartext.
	 * Never place the OTP response bytes in debugfs, even with debug_enabled.
	 */
	if (type == GOODIX_OUTER_WRITE && body[0] == 0xA6)
		dev_dbg(data->dev, "RX-FRAME: redacted OTP response (%u bytes)\n",
			body_len);
	else
		opengoodix_log_packet(data, "RX-FRAME", data->rx_buf,
				      min_t(size_t, sizeof(header) + body_len, 64));
	return 0;
}

static int opengoodix_reset_device(struct opengoodix_data *data)
{
	if (!data->reset_gpio)
		return -EOPNOTSUPP;

	/*
	 * The ACPI mapping translates the profile's physical polarity into
	 * GPIO descriptor logical values. Logical 1 asserts reset for both
	 * active-high and active-low boards.
	 */
	gpiod_set_value_cansleep(data->reset_gpio, 1);
	msleep(data->profile->reset_assert_ms);
	gpiod_set_value_cansleep(data->reset_gpio, 0);
	msleep(data->profile->reset_settle_ms);

	return 0;
}

static bool opengoodix_irq_line_asserted(struct opengoodix_data *data)
{
	bool asserted = false;

	/* Some GPIO irqchips expose the physical level; others only expose edges. */
	if (irq_get_irqchip_state(data->spi->irq, IRQCHIP_STATE_LINE_LEVEL,
				  &asserted))
		return false;
	return asserted;
}

static void opengoodix_pause_irq(struct opengoodix_data *data, int irq,
				 const char *reason)
{
	if (atomic_cmpxchg(&data->irq_backpressure, 0, 1) == 0) {
		dev_warn_ratelimited(data->dev,
				     "Pausing sensor IRQ after %s; use the reset ioctl to recover\n",
				     reason);
		disable_irq_nosync(irq);
	}
}

static irqreturn_t opengoodix_irq_thread(int irq, void *dev_id)
{
	struct opengoodix_data *data = dev_id;
	unsigned int drained;
	int ret = 0;

	if (READ_ONCE(data->dead))
		return IRQ_HANDLED;

	/* The lock order is always read_lock -> io_lock. */
	mutex_lock(&data->read_lock);
	if (READ_ONCE(data->dead))
		goto out_read;
	if (atomic_read(&data->queued_frames) >= RX_QUEUE_DEPTH) {
		if (atomic_cmpxchg(&data->irq_backpressure, 0, 1) == 0)
			disable_irq_nosync(irq);
		goto out_read;
	}

	mutex_lock(&data->io_lock);
	for (drained = 0; drained < RX_DRAIN_MAX_FRAMES; drained++) {
		struct opengoodix_frame *frame;
		size_t frame_len;

		if (READ_ONCE(data->dead))
			break;
		ret = opengoodix_spi_read_frame(data);
		if (ret) {
			WRITE_ONCE(data->state, STATE_ERROR);
			if (ret != -ENODATA)
				dev_dbg(data->dev, "IRQ frame read failed: %d\n", ret);
			opengoodix_pause_irq(data, irq, "empty, invalid or failed SPI frame");
			break;
		}

		frame_len = 4 + get_unaligned_le16(data->rx_buf + 1);
		frame = kmalloc(struct_size(frame, bytes, frame_len), GFP_KERNEL);
		if (!frame) {
			dev_err_ratelimited(data->dev,
					    "RX frame queue allocation failed\n");
			WRITE_ONCE(data->state, STATE_ERROR);
			opengoodix_pause_irq(data, irq, "RX queue allocation failure");
			break;
		}
		INIT_LIST_HEAD(&frame->node);
		frame->len = frame_len;
		frame->offset = 0;
		memcpy(frame->bytes, data->rx_buf, frame_len);
		list_add_tail(&frame->node, &data->rx_frames);
		atomic_inc(&data->queued_frames);
		wake_up_interruptible(&data->read_wq);

		if (atomic_read(&data->queued_frames) >= RX_QUEUE_DEPTH) {
			if (atomic_cmpxchg(&data->irq_backpressure, 0, 1) == 0)
				disable_irq_nosync(irq);
			break;
		}

		/* Drain ACK + response packets in one asserted-level window. */
		if (!opengoodix_irq_line_asserted(data))
			break;
	}
	mutex_unlock(&data->io_lock);

out_read:
	mutex_unlock(&data->read_lock);
	wake_up_interruptible(&data->read_wq);
	return IRQ_HANDLED;
}

static int opengoodix_open(struct inode *inode, struct file *file)
{
	struct opengoodix_data *data =
		container_of(inode->i_cdev, struct opengoodix_data, cdev);

	if (!kref_get_unless_zero(&data->refcount))
		return -ENODEV;
	if (READ_ONCE(data->dead)) {
		kref_put(&data->refcount, opengoodix_data_release);
		return -ENODEV;
	}

	file->private_data = data;
	{
		int ret = nonseekable_open(inode, file);

		if (ret) {
			kref_put(&data->refcount, opengoodix_data_release);
			return ret;
		}
	}
	return 0;
}

static int opengoodix_release(struct inode *inode, struct file *file)
{
	struct opengoodix_data *data = file->private_data;

	kref_put(&data->refcount, opengoodix_data_release);
	return 0;
}

static ssize_t opengoodix_read(struct file *file, char __user *user_buf,
			       size_t count, loff_t *ppos)
{
	struct opengoodix_data *data = file->private_data;
	struct opengoodix_frame *frame;
	size_t available;
	size_t copied;
	bool resume_irq = false;
	int ret;

	if (!count)
		return 0;
	if (!data->profile->transport_enabled)
		return -EOPNOTSUPP;

	for (;;) {
		if (mutex_lock_interruptible(&data->read_lock))
			return -ERESTARTSYS;
		if (READ_ONCE(data->dead)) {
			mutex_unlock(&data->read_lock);
			return -ENODEV;
		}

		if (!list_empty(&data->rx_frames)) {
			frame = list_first_entry(&data->rx_frames,
						  struct opengoodix_frame, node);
			available = frame->len - frame->offset;
			copied = min(count, available);
			if (copy_to_user(user_buf, frame->bytes + frame->offset,
					 copied)) {
				mutex_unlock(&data->read_lock);
				return -EFAULT;
			}
			frame->offset += copied;
			if (frame->offset == frame->len) {
				list_del(&frame->node);
				kfree(frame);
				atomic_dec(&data->queued_frames);
				if (atomic_read(&data->irq_backpressure) &&
				    atomic_read(&data->queued_frames) <= RX_QUEUE_RESUME_DEPTH) {
					atomic_set(&data->irq_backpressure, 0);
					resume_irq = true;
				}
			}
			mutex_unlock(&data->read_lock);
			if (resume_irq && !READ_ONCE(data->dead))
				enable_irq(data->spi->irq);
			return copied;
		}
		if (READ_ONCE(data->state) == STATE_ERROR) {
			mutex_unlock(&data->read_lock);
			return -EIO;
		}
		mutex_unlock(&data->read_lock);

		if (file->f_flags & O_NONBLOCK)
			return -EAGAIN;
		ret = wait_event_interruptible(data->read_wq,
				atomic_read(&data->queued_frames) > 0 ||
				READ_ONCE(data->state) == STATE_ERROR ||
				READ_ONCE(data->dead));
		if (ret)
			return ret;
	}
}

static ssize_t opengoodix_write(struct file *file, const char __user *user_buf,
				size_t count, loff_t *ppos)
{
	struct opengoodix_data *data = file->private_data;
	int ret;

	if (!data->profile->transport_enabled)
		return -EOPNOTSUPP;
	if (count > SPI_MAX_COMMAND_SIZE)
		return -EMSGSIZE;
	if (!count)
		return 0;
	if (mutex_lock_interruptible(&data->io_lock))
		return -ERESTARTSYS;

	if (READ_ONCE(data->dead)) {
		ret = -ENODEV;
		goto out_unlock;
	}
	if (copy_from_user(data->tx_buf, user_buf, count)) {
		ret = -EFAULT;
		goto out_unlock;
	}

	ret = opengoodix_validate_command(data->tx_buf, count);
	if (ret)
		goto out_unlock;

	ret = opengoodix_spi_write_command(data, data->tx_buf, count);
	if (ret) {
		/* A partial header/body write can desynchronize the command stream. */
		WRITE_ONCE(data->state, STATE_ERROR);
		opengoodix_pause_irq(data, data->spi->irq, "partial or failed command write");
	} else {
		ret = count;
	}

out_unlock:
	mutex_unlock(&data->io_lock);
	return ret;
}

static __poll_t opengoodix_poll(struct file *file, poll_table *wait)
{
	struct opengoodix_data *data = file->private_data;
	__poll_t mask = 0;

	poll_wait(file, &data->read_wq, wait);
	if (READ_ONCE(data->dead))
		return EPOLLHUP | EPOLLERR;
	if (atomic_read(&data->queued_frames) > 0)
		mask |= EPOLLIN | EPOLLRDNORM;
	if (READ_ONCE(data->state) == STATE_ERROR)
		mask |= EPOLLERR;
	return mask;
}

static long opengoodix_ioctl(struct file *file, unsigned int cmd,
			     unsigned long arg)
{
	struct opengoodix_data *data = file->private_data;
	int state;
	int ret = 0;

	if (READ_ONCE(data->dead))
		return -ENODEV;

	switch (cmd) {
	case GOODIX_IOC_GET_STATE:
		state = READ_ONCE(data->state);
		if (put_user(state, (int __user *)arg))
			return -EFAULT;
		break;
	case GOODIX_IOC_RESET:
		if (!data->profile->transport_enabled)
			return -EOPNOTSUPP;
		if (mutex_lock_interruptible(&data->read_lock))
			return -ERESTARTSYS;
		if (mutex_lock_interruptible(&data->io_lock)) {
			mutex_unlock(&data->read_lock);
			return -ERESTARTSYS;
		}
		if (READ_ONCE(data->dead)) {
			ret = -ENODEV;
		} else {
			struct opengoodix_frame *frame, *next;

			list_for_each_entry_safe(frame, next, &data->rx_frames, node) {
				list_del(&frame->node);
				kfree(frame);
			}
			atomic_set(&data->queued_frames, 0);
			ret = opengoodix_reset_device(data);
		}
		mutex_unlock(&data->io_lock);
		mutex_unlock(&data->read_lock);
		if (atomic_xchg(&data->irq_backpressure, 0) &&
		    !READ_ONCE(data->dead))
			enable_irq(data->spi->irq);
		if (ret)
			WRITE_ONCE(data->state, STATE_ERROR);
		else
			WRITE_ONCE(data->state, STATE_TRANSPORT_READY);
		wake_up_interruptible(&data->read_wq);
		break;
	default:
		return -ENOTTY;
	}
	return ret;
}

static long opengoodix_compat_ioctl(struct file *file, unsigned int cmd,
				     unsigned long arg)
{
	return opengoodix_ioctl(file, cmd, (unsigned long)compat_ptr(arg));
}

static const struct file_operations opengoodix_fops = {
	.owner = THIS_MODULE,
	.open = opengoodix_open,
	.release = opengoodix_release,
	.read = opengoodix_read,
	.write = opengoodix_write,
	.unlocked_ioctl = opengoodix_ioctl,
	.compat_ioctl = opengoodix_compat_ioctl,
	.poll = opengoodix_poll,
	.llseek = noop_llseek,
};

static int opengoodix_configure_profile(struct spi_device *spi,
					const struct opengoodix_profile *profile)
{
	int ret;

	if (!profile->configure_spi)
		return 0;

	spi->bits_per_word = 8;
	spi->mode = SPI_MODE_0;
	if (profile->cs_high)
		spi->mode |= SPI_CS_HIGH;
	spi->max_speed_hz = profile->max_speed_hz;

	ret = spi_setup(spi);
	if (ret)
		dev_err(&spi->dev, "SPI configuration rejected (mode=0x%x, speed=%u): %d\n",
			spi->mode, spi->max_speed_hz, ret);
	return ret;
}

static int opengoodix_setup_reset_gpio(struct opengoodix_data *data)
{
	struct acpi_gpio_params reset_params = {
		.crs_entry_index = data->profile->reset_crs_index,
		.line_index = 0,
		.active_low = !data->profile->reset_active_high,
	};
	struct acpi_gpio_mapping reset_mapping[] = {
		{ "reset-gpios", &reset_params, 1 },
		{ }
	};
	int ret;

	if (data->profile->reset_crs_index < 0)
		return 0;

	ret = devm_acpi_dev_add_driver_gpios(data->dev, reset_mapping);
	if (ret) {
		dev_err(data->dev, "Failed to map ACPI reset GPIO _CRS index %d: %d\n",
			data->profile->reset_crs_index, ret);
		return ret;
	}

	/* Logical output HIGH asserts reset; ACPI mapping applies the profile polarity. */
	data->reset_gpio = devm_gpiod_get(data->dev, "reset", GPIOD_OUT_HIGH);
	if (IS_ERR(data->reset_gpio)) {
		ret = PTR_ERR(data->reset_gpio);
		data->reset_gpio = NULL;
		dev_err(data->dev, "Failed to acquire ACPI reset GPIO: %d\n", ret);
		return ret;
	}

	return 0;
}

static ssize_t driver_serial_show(struct device *dev,
			     struct device_attribute *attr, char *buf)
{
	(void)dev;
	(void)attr;
	return sysfs_emit(buf, "%s\n", DRIVER_SERIAL_NUMBER);
}

static ssize_t driver_version_show(struct device *dev,
			      struct device_attribute *attr, char *buf)
{
	(void)dev;
	(void)attr;
	return sysfs_emit(buf, "%s\n", DRIVER_VERSION);
}

static ssize_t build_id_show(struct device *dev,
			 struct device_attribute *attr, char *buf)
{
	(void)dev;
	(void)attr;
	return sysfs_emit(buf, "%s\n", OPENGOODIX_BUILD_ID);
}

static ssize_t profile_name_show(struct device *dev,
				 struct device_attribute *attr, char *buf)
{
	struct opengoodix_data *data = dev_get_drvdata(dev);

	(void)attr;
	if (!data)
		return -ENODEV;
	return sysfs_emit(buf, "%s\n", data->profile->name);
}

static ssize_t profile_id_show(struct device *dev,
			       struct device_attribute *attr, char *buf)
{
	struct opengoodix_data *data = dev_get_drvdata(dev);

	(void)attr;
	if (!data)
		return -ENODEV;
	return sysfs_emit(buf, "0x%04x\n", data->profile->profile_id);
}

static DEVICE_ATTR_RO(driver_serial);
static DEVICE_ATTR_RO(driver_version);
static DEVICE_ATTR_RO(build_id);
static DEVICE_ATTR_RO(profile_name);
static DEVICE_ATTR_RO(profile_id);

static struct attribute *opengoodix_device_attrs[] = {
	&dev_attr_driver_serial.attr,
	&dev_attr_driver_version.attr,
	&dev_attr_build_id.attr,
	&dev_attr_profile_name.attr,
	&dev_attr_profile_id.attr,
	NULL,
};

static const struct attribute_group opengoodix_device_attr_group = {
	.attrs = opengoodix_device_attrs,
};

static const struct attribute_group *opengoodix_device_groups[] = {
	&opengoodix_device_attr_group,
	NULL,
};

static int opengoodix_register_chardev(struct opengoodix_data *data)
{
	int ret;

	if (!opengoodix_class)
		return -ENODEV;

	ret = alloc_chrdev_region(&data->devt, 0, 1, data->instance_name);
	if (ret)
		return ret;
	data->chrdev_region_allocated = true;

	cdev_init(&data->cdev, &opengoodix_fops);
	data->cdev.owner = THIS_MODULE;
	ret = cdev_add(&data->cdev, data->devt, 1);
	if (ret)
		return ret;
	data->cdev_added = true;

data->char_device = device_create_with_groups(opengoodix_class, data->dev,
						      data->devt, data,
						      opengoodix_device_groups,
						      "%s", data->instance_name);
	if (IS_ERR(data->char_device)) {
		ret = PTR_ERR(data->char_device);
		data->char_device = NULL;
		return ret;
	}

	return 0;
}

static void opengoodix_unregister_chardev(struct opengoodix_data *data)
{
	if (data->char_device) {
		device_destroy(opengoodix_class, data->devt);
		data->char_device = NULL;
	}
	if (data->cdev_added) {
		cdev_del(&data->cdev);
		data->cdev_added = false;
	}
	if (data->chrdev_region_allocated) {
		unregister_chrdev_region(data->devt, 1);
		data->chrdev_region_allocated = false;
	}
}

static int opengoodix_probe(struct spi_device *spi)
{
	const struct acpi_device_id *match;
	const struct opengoodix_profile *profile;
	struct opengoodix_data *data;
	struct device *dev = &spi->dev;
	int ret;

	match = acpi_match_device(spi->dev.driver->acpi_match_table, dev);
	if (!match)
		return -ENODEV;
	profile = (const struct opengoodix_profile *)match->driver_data;
	if (!profile)
		return -ENODEV;
	if (!profile->transport_enabled && !enable_profile_only)
		return -ENODEV;

	data = kzalloc(sizeof(*data), GFP_KERNEL);
	if (!data)
		return -ENOMEM;

	kref_init(&data->refcount);
	data->dev = get_device(dev);
	if (!data->dev) {
		kfree(data);
		return -ENODEV;
	}
	data->spi = spi;
	data->profile = profile;
	snprintf(data->instance_name, sizeof(data->instance_name),
		 "%s-%s", DRIVER_NAME, dev_name(dev));
	data->state = profile->transport_enabled ?
		STATE_TRANSPORT_READY : STATE_PROFILE_ONLY;
	mutex_init(&data->io_lock);
	mutex_init(&data->read_lock);
	init_waitqueue_head(&data->read_wq);
	INIT_LIST_HEAD(&data->rx_frames);
	atomic_set(&data->queued_frames, 0);
	atomic_set(&data->irq_backpressure, 0);
	spin_lock_init(&data->log_lock);

	data->tx_buf = kmalloc(SPI_MAX_COMMAND_SIZE, GFP_KERNEL);
	data->rx_buf = kmalloc(SPI_MAX_FRAME_SIZE, GFP_KERNEL);
	if (!data->tx_buf || !data->rx_buf) {
		ret = -ENOMEM;
		goto err_put;
	}

	ret = kfifo_alloc(&data->log_fifo, LOG_FIFO_SIZE, GFP_KERNEL);
	if (ret)
		goto err_put;
	data->log_fifo_allocated = true;

	ret = opengoodix_configure_profile(spi, profile);
	if (ret)
		goto err_put;

	if (profile->transport_enabled) {
		ret = opengoodix_setup_reset_gpio(data);
		if (ret)
			goto err_put;

		if (spi->irq <= 0) {
			dev_err(dev, "GXFP51A0 profile requires an ACPI IRQ\n");
			ret = -EINVAL;
			goto err_put;
		}

		ret = request_threaded_irq(spi->irq, NULL, opengoodix_irq_thread,
					   IRQF_ONESHOT, DRIVER_NAME, data);
		if (ret) {
			dev_err(dev, "Failed to request sensor IRQ %d: %d\n",
				spi->irq, ret);
			goto err_put;
		}
		data->irq_requested = true;

		ret = opengoodix_reset_device(data);
		if (ret)
			goto err_free_irq;
	}

	ret = opengoodix_register_chardev(data);
	if (ret)
		goto err_free_irq;

	data->debugfs_dir = debugfs_create_dir(data->instance_name, NULL);
	if (!IS_ERR_OR_NULL(data->debugfs_dir))
		debugfs_create_file("spi_log", 0400, data->debugfs_dir, data,
				    &opengoodix_debugfs_fops);
	else
		data->debugfs_dir = NULL;

	spi_set_drvdata(spi, data);
	dev_info(dev,
		 "OpenGoodixSPI bound profile '%s' (transport=%s, mode=0x%x, speed=%u Hz, IRQ=%d); no firmware or protocol probe was sent\n",
		 profile->name,
		 profile->transport_enabled ? "enabled" : "passive",
		 spi->mode, spi->max_speed_hz, spi->irq);
	return 0;

err_free_irq:
	opengoodix_unregister_chardev(data);
	if (data->irq_requested) {
		free_irq(spi->irq, data);
		data->irq_requested = false;
	}
err_put:
	kref_put(&data->refcount, opengoodix_data_release);
	return ret;
}

static void opengoodix_remove(struct spi_device *spi)
{
	struct opengoodix_data *data = spi_get_drvdata(spi);

	if (!data)
		return;

	WRITE_ONCE(data->dead, true);
	WRITE_ONCE(data->state, STATE_OFFLINE);
	wake_up_interruptible(&data->read_wq);

	if (data->irq_requested) {
		free_irq(spi->irq, data);
		data->irq_requested = false;
	}

	/* Drain any operation that passed its initial dead check before remove. */
	mutex_lock(&data->read_lock);
	mutex_lock(&data->io_lock);
	mutex_unlock(&data->io_lock);
	mutex_unlock(&data->read_lock);

	debugfs_remove_recursive(data->debugfs_dir);
	data->debugfs_dir = NULL;
	opengoodix_unregister_chardev(data);
	spi_set_drvdata(spi, NULL);

	dev_info(&spi->dev, "OpenGoodixSPI transport removed\n");
	kref_put(&data->refcount, opengoodix_data_release);
}

static const struct acpi_device_id opengoodix_acpi_match[] = {
	{ "GXFP51A0", (kernel_ulong_t)&profile_gxfp51a0 },
	{ "GXFP5187", (kernel_ulong_t)&profile_gxfp5187 },
	{ "GXFP3287", (kernel_ulong_t)&profile_gxfp3287 },
	{ }
};
MODULE_DEVICE_TABLE(acpi, opengoodix_acpi_match);

static const struct spi_device_id opengoodix_spi_id[] = {
	{ "opengoodix", 0 },
	{ }
};
MODULE_DEVICE_TABLE(spi, opengoodix_spi_id);

static struct spi_driver opengoodix_driver = {
	.driver = {
		.name = DRIVER_NAME,
		.acpi_match_table = opengoodix_acpi_match,
	},
	.probe = opengoodix_probe,
	.remove = opengoodix_remove,
	.id_table = opengoodix_spi_id,
};

static int __init opengoodix_init(void)
{
	int ret;

#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 4, 0)
	opengoodix_class = class_create(DRIVER_CLASS);
#else
	opengoodix_class = class_create(THIS_MODULE, DRIVER_CLASS);
#endif
	if (IS_ERR(opengoodix_class)) {
		ret = PTR_ERR(opengoodix_class);
		opengoodix_class = NULL;
		return ret;
	}

	ret = spi_register_driver(&opengoodix_driver);
	if (ret) {
		class_destroy(opengoodix_class);
		opengoodix_class = NULL;
		return ret;
	}

	return 0;
}

static void __exit opengoodix_exit(void)
{
	spi_unregister_driver(&opengoodix_driver);
	class_destroy(opengoodix_class);
	opengoodix_class = NULL;
}

module_init(opengoodix_init);
module_exit(opengoodix_exit);

MODULE_AUTHOR("OpenGoodixSPI Contributors");
MODULE_DESCRIPTION("OpenGoodixSPI multi-profile Goodix SPI transport driver");
MODULE_VERSION(DRIVER_VERSION);
MODULE_INFO(driver_serial, DRIVER_SERIAL_NUMBER);
MODULE_INFO(release_id, DRIVER_RELEASE_ID);
MODULE_INFO(build_id, OPENGOODIX_BUILD_ID);
MODULE_LICENSE("GPL");
