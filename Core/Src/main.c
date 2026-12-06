/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Main program body
  ******************************************************************************
  */
/* USER CODE END Header */
#include "main.h"
#include "i2c.h"
#include "usart.h"
#include "gpio.h"

/* USER CODE BEGIN Includes */
#include <stdio.h>
#include "max30102_for_stm32_hal.h"
/* USER CODE END Includes */

/* USER CODE BEGIN PV */
max30102_t max30102;
/* USER CODE END PV */

void SystemClock_Config(void);

/* USER CODE BEGIN 0 */

/* Сюда библиотека передаёт каждый прочитанный сэмпл — печатаем как есть */
void max30102_plot(uint32_t ir_sample, uint32_t red_sample)
{
    printf("IR=%lu RED=%lu\r\n", ir_sample, red_sample);
}

/* Перенаправление printf в UART1 */
int __io_putchar(int ch)
{
    HAL_UART_Transmit(&huart1, (uint8_t *)&ch, 1, HAL_MAX_DELAY);
    return ch;
}

/* USER CODE END 0 */

int main(void)
{
  HAL_Init();
  SystemClock_Config();
  MX_GPIO_Init();
  MX_I2C1_Init();
  MX_USART1_UART_Init();

  /* USER CODE BEGIN 2 */
  printf("UART OK\r\n");
  HAL_Delay(100);

  if (HAL_I2C_IsDeviceReady(&hi2c1, 0x57 << 1, 3, 100) != HAL_OK) {
      printf("MAX30102 NOT FOUND!\r\n");
      Error_Handler();
  }
  printf("MAX30102 OK\r\n");

  max30102_init(&max30102, &hi2c1);
  max30102_reset(&max30102);
  HAL_Delay(100);
  max30102_shutdown(&max30102, 0);
  max30102_clear_fifo(&max30102);

  max30102_set_fifo_config(&max30102, max30102_smp_ave_4, 1, 15);
  max30102_set_mode(&max30102, max30102_spo2);
  max30102_set_adc_resolution(&max30102, max30102_adc_4096);
  max30102_set_sampling_rate(&max30102, max30102_sr_100);
  max30102_set_led_pulse_width(&max30102, max30102_pw_18_bit);
  max30102_set_led_current_1(&max30102, 6.0f);
  max30102_set_led_current_2(&max30102, 6.0f);

  printf("Start...\r\n");
  HAL_Delay(100);
  /* USER CODE END 2 */

  while (1)
  {
      max30102_read_fifo(&max30102);
      HAL_Delay(20);
  }
}

void SystemClock_Config(void)
{
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSE;
  RCC_OscInitStruct.HSEState = RCC_HSE_ON;
  RCC_OscInitStruct.HSEPredivValue = RCC_HSE_PREDIV_DIV1;
  RCC_OscInitStruct.HSIState = RCC_HSI_ON;
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
  RCC_OscInitStruct.PLL.PLLSource = RCC_PLLSOURCE_HSE;
  RCC_OscInitStruct.PLL.PLLMUL = RCC_PLL_MUL9;
  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK) Error_Handler();

  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK|RCC_CLOCKTYPE_SYSCLK
                              |RCC_CLOCKTYPE_PCLK1|RCC_CLOCKTYPE_PCLK2;
  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV2;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV1;
  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_2) != HAL_OK) Error_Handler();
}

void Error_Handler(void)
{
  __disable_irq();
  while (1) {}
}
